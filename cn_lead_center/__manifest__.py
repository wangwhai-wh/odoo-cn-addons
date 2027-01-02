# -*- coding: utf-8 -*-
{
    "name": "Lead Acquisition Center",
    "version": "20.0.1.1.0",
    "category": "CRM",
    "summary": "QR attribution, SLA assignment, referrals, webhooks and channel ROI",
    "description": """
Lead Acquisition Center for Odoo 20
====================================

Phase 2 compliant acquisition operations:

* Channel tracking links, QR posters, visit attribution and UTM landing data.
* Public forms, idempotent events, phone/email/social deduplication.
* Fixed/round-robin assignment and first-response SLA tracking board.
* Referral codes, referral relations and won-lead reward approval.
* Generic signed webhooks for WeCom customer-service gateways and ad leads.
* Channel cost, conversion and ROI statistics.
* cn_social_crm message-to-lead merging.

No personal-WeChat hooks, scraping, purchased lead lists or illegal multi-level
distribution rebates are included.
""",
    "author": "wangwhai",
    "website": "https://github.com/wangwhai-wh/odoo-cn-addons",
    "license": "LGPL-3",
    "depends": [
        "crm",
        "mail",
        "utm",
        "cn_social_crm",
    ],
    "data": [
        "security/ir.access.csv",
        "data/default_channels.xml",
        "data/cron_data.xml",
        "views/lead_channel_views.xml",
        "views/lead_event_views.xml",
        "views/lead_visit_views.xml",
        "views/lead_referral_views.xml",
        "views/lead_adapter_views.xml",
        "views/crm_lead_views.xml",
        "views/lead_roi_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
