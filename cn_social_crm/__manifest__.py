# -*- coding: utf-8 -*-
{
    "name": "Social CRM Leads (WeChat OA / WeCom)",
    "version": "20.0.1.0.6",
    "category": "CRM",
    "summary": "WeChat Official Account and WeCom inbound messages to CRM leads",
    "description": """
Social CRM Leads for Odoo 20
============================

First-phase self-hosted replacement for the unavailable Odoo Enterprise
Social Marketing application.

* Receive WeChat Official Account and WeCom server callbacks.
* Verify signatures and decrypt encrypted callbacks.
* Store inbound messages/events with idempotency keys.
* Create CRM leads from text messages and new-follower events.
* Link generated leads back to the original social messages.

The module does not perform personal-WeChat automation, message scraping,
or any action that violates platform terms. It only uses official server
APIs/callbacks.
""",
    "author": "wangwhai",
    "website": "https://github.com/wangwhai-wh/odoo-cn-addons",
    "license": "LGPL-3",
    "depends": [
        "crm",
        "mail",
        "cn_wechat_login",
    ],
    "data": [
        "security/ir.access.csv",
        "data/utm_source.xml",
        "views/social_message_views.xml",
        "views/crm_lead_views.xml",
        "views/res_config_settings_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
