from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _get_translation_frontend_modules_name(cls):
        # The website only sends the translations of modules whose name
        # contains "website" to the browser; add ours so the product page
        # badge is translated.
        return super()._get_translation_frontend_modules_name() + ['product_instock']
