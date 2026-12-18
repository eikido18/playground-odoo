from lxml import html

from odoo.fields import Command
from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestFirstAvailableCombination(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.website = cls.env.ref('base.default_website')
        cls.warehouse = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.website.company_id.id)], limit=1,
        )
        cls.website.warehouse_id = cls.warehouse
        attribute = cls.env['product.attribute'].create({
            'name': "Size",
            'create_variant': 'always',
            'value_ids': [
                Command.create({'name': name, 'sequence': sequence})
                for sequence, name in enumerate(("S", "M", "L"))
            ],
        })
        cls.template = cls.env['product.template'].create({
            'name': "Instock Variants Product",
            'type': 'consu',
            'is_storable': True,
            'allow_out_of_stock_order': True,
            'list_price': 100.0,
            'website_published': True,
            'attribute_line_ids': [Command.create({
                'attribute_id': attribute.id,
                'value_ids': [Command.set(attribute.value_ids.ids)],
            })],
        })
        cls.small, cls.medium, cls.large = cls.template.product_variant_ids

    def _set_stock(self, variant, quantity, warehouse=None):
        location = (warehouse or self.warehouse).lot_stock_id
        self.env['stock.quant']._update_available_quantity(variant, location, quantity)

    def _get_default_variant(self, template=None, website=None):
        template = (template or self.template).with_context(
            website_id=(website or self.website).id,
        )
        return template._get_variant_for_combination(template._get_first_available_combination())

    def _get_product_page_variant_id(self):
        response = self.url_open(self.template.website_url)
        self.assertEqual(response.status_code, 200)
        [button] = html.fromstring(response.content).xpath(
            "//div[@id='add_to_cart_wrap']//button[@name='add_to_cart']"
        )
        return int(button.get('data-product-id'))

    def test_prefers_in_stock_variant(self):
        """The first variant in stock is selected, also when out-of-stock orders are allowed."""
        self._set_stock(self.medium, 5)
        self._set_stock(self.large, 5)
        for allow_out_of_stock_order in (True, False):
            with self.subTest(allow_out_of_stock_order=allow_out_of_stock_order):
                self.template.allow_out_of_stock_order = allow_out_of_stock_order
                self.assertEqual(self._get_default_variant(), self.medium)

    def test_keeps_first_variant_when_in_stock(self):
        self._set_stock(self.small, 1)
        self._set_stock(self.medium, 5)
        self.assertEqual(self._get_default_variant(), self.small)

    def test_falls_back_to_first_variant(self):
        """Without any stock, the standard first combination is kept."""
        for allow_out_of_stock_order in (True, False):
            with self.subTest(allow_out_of_stock_order=allow_out_of_stock_order):
                self.template.allow_out_of_stock_order = allow_out_of_stock_order
                self.assertEqual(self._get_default_variant(), self.small)

    def test_necessary_values(self):
        """The requested values are kept, even if another variant is in stock."""
        self._set_stock(self.medium, 5)
        necessary_values = self.large.product_template_attribute_value_ids
        template = self.template.with_context(website_id=self.website.id)
        self.assertEqual(
            template._get_first_available_combination(necessary_values), necessary_values,
        )

    def test_uses_website_warehouse(self):
        """Only the stock of the website's warehouse counts."""
        other_warehouse = self.env['stock.warehouse'].create({
            'name': "Other Warehouse",
            'code': "OTHWH",
            'company_id': self.website.company_id.id,
        })
        self._set_stock(self.medium, 5, warehouse=other_warehouse)
        self._set_stock(self.large, 5)
        self.assertEqual(self._get_default_variant(), self.large)

    def test_not_storable_product(self):
        self.template.is_storable = False
        self.assertEqual(self._get_default_variant(), self.small)

    def test_outside_website(self):
        """Without a website (e.g. backend quotation), the standard order is kept."""
        self._set_stock(self.medium, 5)
        self.assertEqual(
            self.template._get_first_available_combination(),
            self.small.product_template_attribute_value_ids,
        )

    def test_product_page(self):
        """The product page opens on the variant in stock for a public visitor."""
        self.assertEqual(self._get_product_page_variant_id(), self.small.id)
        self._set_stock(self.medium, 5)
        self.assertEqual(self._get_product_page_variant_id(), self.medium.id)
