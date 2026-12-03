from odoo.tests import HttpCase, TransactionCase, tagged

# "In stock" badge, translated by this module (es/fr/de: Odoo's own wording)
TRANSLATIONS = {
    'sv_SE': "I lager",
    'nb_NO': "På lager",
    'es_ES': "En stock",
    'fr_FR': "En stock",
    'de_DE': "Auf Lager",
}
# Core "Out of Stock" badge: Odoo translates it, except in Norwegian
OUT_OF_STOCK = {
    'sv_SE': "Slut i lager",
    'nb_NO': "Utsolgt",
    'es_ES': "Agotado",
    'fr_FR': "En rupture de stock",
    'de_DE': "Nicht vorrätig",
}


class ProductInstockCommon(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env['stock.warehouse'].search(
            [('company_id', '=', cls.env.company.id)], limit=1,
        )
        cls.in_stock_product, cls.out_of_stock_product = cls.env['product.product'].create([
            {
                'name': name,
                'type': 'consu',
                'is_storable': True,
                'allow_out_of_stock_order': False,
                'website_published': True,
            } for name in ("Instock Product", "Outofstock Product")
        ])
        cls.env['stock.quant']._update_available_quantity(
            cls.in_stock_product, cls.warehouse.lot_stock_id, 5,
        )


@tagged('post_install', '-at_install')
class TestProductInstock(ProductInstockCommon):

    def test_is_in_stock(self):
        self.assertTrue(self.in_stock_product.product_tmpl_id.is_in_stock)
        self.assertFalse(self.out_of_stock_product.product_tmpl_id.is_in_stock)


@tagged('post_install', '-at_install')
class TestProductInstockWebsite(HttpCase, ProductInstockCommon):

    def test_in_stock_badge_on_product_page(self):
        if self.env['ir.module.module']._get('website_sale_collect').state == 'installed':
            # Click & Collect replaces the availability widget
            self.env.ref('website.default_website').in_store_dm_id.is_published = False
        self.start_tour(
            self.in_stock_product.website_url, 'product_instock_in_stock_badge', login="",
        )
        self.start_tour(
            self.out_of_stock_product.website_url, 'product_instock_no_badge', login="",
        )


@tagged('post_install', '-at_install')
class TestProductInstockTranslation(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for lang in TRANSLATIONS:
            cls.env['res.lang']._activate_lang(lang)
        cls.env['ir.module.module']._load_module_terms(['product_instock'], list(TRANSLATIONS))

    def test_backend_label_translated(self):
        field = self.env['ir.model.fields']._get('product.template', 'is_in_stock')
        for lang, expected in TRANSLATIONS.items():
            self.assertEqual(field.with_context(lang=lang).field_description, expected)

    def test_website_badge_translations_sent(self):
        """The product page badge is translated in the browser, so the
        website must send this module's translations to it."""
        for lang, expected in TRANSLATIONS.items():
            res = self.url_open(f'/website/translations?lang={lang}')
            self.assertEqual(res.status_code, 200)
            module = res.json()['modules'].get('product_instock')
            self.assertTrue(module, "product_instock translations not sent to the website")
            self.assertIn({'id': "In stock", 'string': expected}, module['messages'])

    def test_website_out_of_stock_translated(self):
        """The core "Out of Stock" badge is translated in every language:
        by Odoo, and by this module for Norwegian, which Odoo lacks."""
        for lang, expected in OUT_OF_STOCK.items():
            res = self.url_open(f'/website/translations?lang={lang}')
            translated = {
                message['string']
                for module in res.json()['modules'].values()
                for message in module['messages']
                if message['id'] == "Out of Stock"
            }
            self.assertEqual(translated, {expected}, lang)
