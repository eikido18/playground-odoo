from odoo import models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def _get_first_available_combination(self, necessary_values=None):
        """Override of `website_sale` to prefer in-stock variants on the website,
        also for products that can be sold when out of stock.

        `website_sale` already skips the sold out variants, but it never considers a
        variant as sold out when `allow_out_of_stock_order` is set. Falls back to the
        standard combination if no in-stock variant is found.
        """
        res = super()._get_first_available_combination(necessary_values)
        website = self.env.website
        if not website or not self.is_storable or not self.allow_out_of_stock_order:
            return res

        for combination in self._get_possible_combinations(necessary_values):
            variant = self._get_variant_for_combination(combination)
            if variant and website._get_product_available_qty(variant.sudo()) > 0:
                return combination
        return res
