# -*- coding: utf-8 -*-
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    cn_social_auto_create_lead = fields.Boolean(
        string="Automatically create CRM leads",
        default=True,
        config_parameter="cn_social_crm.auto_create_lead",
        help="Create a CRM lead for eligible text messages and subscription events.",
    )
    cn_social_oa_token = fields.Char(
        string="Official Account Callback Token",
        config_parameter="cn_social_crm.oa_token",
        help="Token configured in the WeChat Official Account server configuration.",
    )
    cn_social_oa_aes_key = fields.Char(
        string="Official Account EncodingAESKey",
        config_parameter="cn_social_crm.oa_aes_key",
        help="Required only when the Official Account callback uses compatible or safe encryption mode.",
    )
    cn_social_wecom_token = fields.Char(
        string="WeCom Callback Token",
        config_parameter="cn_social_crm.wecom_token",
        help="Token configured in the WeCom application receive-message configuration.",
    )
    cn_social_wecom_aes_key = fields.Char(
        string="WeCom EncodingAESKey",
        config_parameter="cn_social_crm.wecom_aes_key",
        help="EncodingAESKey configured in the WeCom application receive-message configuration.",
    )
