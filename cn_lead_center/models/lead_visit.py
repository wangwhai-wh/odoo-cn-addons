# -*- coding: utf-8 -*-
import hashlib

from odoo import api, fields, models


class LeadVisit(models.Model):
    _name = "cn.lead.visit"
    _description = "Channel Landing Visit"
    _order = "visited_at desc, id desc"
    _rec_name = "visit_key"

    channel_id = fields.Many2one(
        "cn.lead.channel", string="Channel", required=True, index=True
    )
    visit_key = fields.Char(string="Visit Key", required=True, index=True)
    visited_at = fields.Datetime(string="Visited At", default=fields.Datetime.now)
    landing_url = fields.Char(string="Landing URL")
    referrer = fields.Char(string="Referrer")
    utm_source = fields.Char(string="UTM Source", index=True)
    utm_medium = fields.Char(string="UTM Medium")
    utm_campaign = fields.Char(string="UTM Campaign", index=True)
    utm_content = fields.Char(string="UTM Content")
    utm_term = fields.Char(string="UTM Term")
    visitor_hash = fields.Char(string="Visitor Hash", index=True)
    user_agent = fields.Char(string="User Agent")
    event_ids = fields.One2many("cn.lead.event", "visit_id", string="Events")
    lead_ids = fields.One2many("crm.lead", "first_visit_id", string="First-touch Leads")
    event_count = fields.Integer(compute="_compute_counts")
    lead_count = fields.Integer(compute="_compute_counts")

    _sql_constraints = [
        (
            "channel_visit_key_uniq",
            "unique(channel_id, visit_key)",
            "The visit key must be unique per channel.",
        )
    ]

    @api.depends("event_ids", "lead_ids")
    def _compute_counts(self):
        for visit in self:
            visit.event_count = len(visit.event_ids)
            visit.lead_count = len(visit.lead_ids)

    @api.model
    def hash_visitor(self, ip_address, user_agent):
        raw = "%s|%s" % (ip_address or "", user_agent or "")
        return hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:32]

    @api.model
    def register_visit(self, channel, values=None):
        values = dict(values or {})
        visit_key = (values.get("visit_key") or "").strip()
        if not visit_key:
            return self.browse(), False

        existing = self.sudo().search(
            [("channel_id", "=", channel.id), ("visit_key", "=", visit_key)],
            limit=1,
        )
        if existing:
            return existing, False

        allowed = {
            "landing_url",
            "referrer",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_content",
            "utm_term",
            "visitor_hash",
            "user_agent",
        }
        create_values = {
            key: str(values[key])[:500]
            for key in allowed
            if values.get(key)
        }
        create_values.update(
            {
                "channel_id": channel.id,
                "visit_key": visit_key[:128],
                "visited_at": fields.Datetime.now(),
            }
        )
        return self.sudo().create(create_values), True

    def action_view_events(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Acquisition Events",
            "res_model": "cn.lead.event",
            "view_mode": "list,form",
            "domain": [("visit_id", "=", self.id)],
        }
