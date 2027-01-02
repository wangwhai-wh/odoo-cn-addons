# -*- coding: utf-8 -*-
import hashlib
import hmac
import secrets

from odoo import _, api, fields, models


class LeadAdapter(models.Model):
    _name = "cn.lead.adapter"
    _description = "Inbound Lead API Adapter"
    _order = "id desc"

    name = fields.Char(string="Adapter Name", required=True)
    adapter_type = fields.Selection(
        [
            ("wecom_kf", "WeCom Customer Service"),
            ("ad_generic", "Advertising Platform Generic Webhook"),
            ("official_form", "Official Website Form"),
            ("other", "Other Webhook"),
        ],
        string="Type",
        required=True,
        default="ad_generic",
    )
    channel_id = fields.Many2one(
        "cn.lead.channel", string="Default Channel", required=True
    )
    active = fields.Boolean(default=True)
    token = fields.Char(
        string="URL Token",
        required=True,
        default=lambda self: secrets.token_urlsafe(24),
        copy=False,
        index=True,
    )
    secret = fields.Char(string="Signing Secret", copy=False)
    webhook_url = fields.Char(string="Webhook URL", compute="_compute_webhook_url")
    event_ids = fields.One2many("cn.lead.event", "adapter_id", string="Events")
    event_count = fields.Integer(compute="_compute_counts")
    last_received_at = fields.Datetime(string="Last Received At", readonly=True)

    @api.depends("event_ids")
    def _compute_counts(self):
        for adapter in self:
            adapter.event_count = len(adapter.event_ids)

    @api.depends("adapter_type", "token")
    def _compute_webhook_url(self):
        base_url = (
            self.env["ir.config_parameter"].sudo().get_str("web.base.url")
            or "http://localhost:8069"
        ).rstrip("/")
        for adapter in self:
            if adapter.adapter_type and adapter.token:
                adapter.webhook_url = "%s/cn_lead_center/webhook/%s/%s" % (
                    base_url,
                    adapter.adapter_type,
                    adapter.token,
                )
            else:
                adapter.webhook_url = False

    def action_reset_token(self):
        self.ensure_one()
        self.token = secrets.token_urlsafe(24)
        return True

    def verify_signature(self, raw_body, signature):
        self.ensure_one()
        if not self.secret:
            return True
        if not signature:
            return False
        expected = hmac.new(
            self.secret.encode("utf-8"),
            (raw_body or "").encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        provided = signature.replace("sha256=", "").strip()
        return hmac.compare_digest(expected, provided)

    def action_view_events(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Adapter Events",
            "res_model": "cn.lead.event",
            "view_mode": "list,form",
            "domain": [("adapter_id", "=", self.id)],
        }
