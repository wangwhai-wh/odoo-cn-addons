# -*- coding: utf-8 -*-
import re
from urllib.parse import quote

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class LeadChannel(models.Model):
    _name = "cn.lead.channel"
    _description = "Acquisition Channel"
    _order = "sequence, id"

    name = fields.Char(string="Channel Name", required=True)
    code = fields.Char(string="Tracking Code", required=True, index=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    channel_type = fields.Selection(
        [
            ("website", "Website / Landing Page"),
            ("wechat_oa", "WeChat Official Account"),
            ("wecom", "WeCom / Customer Service"),
            ("offline", "Offline Event / Store"),
            ("referral", "Referral"),
            ("ad", "Advertising Platform"),
            ("other", "Other"),
        ],
        string="Channel Type",
        default="other",
        required=True,
    )

    source_id = fields.Many2one("utm.source", string="UTM Source")
    medium_id = fields.Many2one("utm.medium", string="UTM Medium")
    campaign_id = fields.Many2one("utm.campaign", string="UTM Campaign")

    team_id = fields.Many2one("crm.team", string="Sales Team")
    assignment_type = fields.Selection(
        [
            ("manual", "Manual Assignment"),
            ("fixed", "Fixed Owner"),
            ("round_robin", "Round Robin"),
        ],
        string="Assignment Mode",
        default="manual",
        required=True,
    )
    owner_id = fields.Many2one("res.users", string="Fixed Owner")
    member_ids = fields.Many2many(
        "res.users",
        "cn_lead_channel_user_rel",
        "channel_id",
        "user_id",
        string="Round-robin Salespersons",
    )
    last_assigned_user_id = fields.Many2one(
        "res.users", string="Last Assigned User", readonly=True, copy=False
    )
    sla_minutes = fields.Integer(
        string="First Response SLA (minutes)",
        default=30,
        help="0 means no SLA deadline is generated.",
    )

    target_url = fields.Char(
        string="Landing URL",
        help="Where the tracking QR/short link redirects. Empty means built-in demo form.",
    )
    poster_title = fields.Char(string="Poster Title", default="扫码咨询")
    poster_subtitle = fields.Char(
        string="Poster Subtitle", default="提交需求，销售顾问将尽快与您联系"
    )
    track_url = fields.Char(string="Tracking Link", compute="_compute_tracking_urls")
    qr_image_url = fields.Char(string="QR Image URL", compute="_compute_tracking_urls")

    ad_cost = fields.Monetary(
        string="Period Ad Cost", currency_field="currency_id", default=0.0
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.company.currency_id.id,
    )

    event_ids = fields.One2many("cn.lead.event", "channel_id", string="Events")
    visit_ids = fields.One2many("cn.lead.visit", "channel_id", string="Visits")
    adapter_ids = fields.One2many("cn.lead.adapter", "channel_id", string="Adapters")
    lead_ids = fields.One2many("crm.lead", "acquisition_channel_id", string="Leads")
    event_count = fields.Integer(compute="_compute_counts", store=True)
    visit_count = fields.Integer(compute="_compute_counts", store=True)
    lead_count = fields.Integer(compute="_compute_counts", store=True)
    opportunity_count = fields.Integer(compute="_compute_roi", store=True)
    won_count = fields.Integer(compute="_compute_roi", store=True)
    won_amount = fields.Monetary(
        string="Won Revenue", currency_field="currency_id", compute="_compute_roi", store=True
    )
    conversion_rate = fields.Float(
        string="Lead-to-Won Rate (%)", compute="_compute_roi", store=True
    )
    cost_per_lead = fields.Monetary(
        string="Cost per Lead", currency_field="currency_id", compute="_compute_roi", store=True
    )
    roi = fields.Float(string="ROI (%)", compute="_compute_roi", store=True)

    _sql_constraints = [
        ("code_uniq", "unique(code)", "The tracking code must be unique."),
    ]

    @api.constrains("code")
    def _check_code(self):
        pattern = re.compile(r"^[A-Za-z0-9_-]{2,40}$")
        for channel in self:
            if channel.code and not pattern.match(channel.code):
                raise ValidationError(
                    _("Tracking code only allows letters, digits, '-' and '_' (2-40 chars).")
                )

    def _public_base_url(self):
        return (
            self.env["ir.config_parameter"].sudo().get_str("web.base.url")
            or "http://localhost:8069"
        ).rstrip("/")

    @api.depends("code", "target_url")
    def _compute_tracking_urls(self):
        base_url = self._public_base_url()
        for channel in self:
            if not channel.code:
                channel.track_url = False
                channel.qr_image_url = False
                continue
            track_url = "%s/cn_lead_center/r/%s" % (base_url, channel.code)
            qr_value = quote(track_url, safe="")
            channel.track_url = track_url
            channel.qr_image_url = (
                "%s/report/barcode/QR/%s?width=240&height=240" % (base_url, qr_value)
            )

    @api.depends("event_ids", "visit_ids", "lead_ids")
    def _compute_counts(self):
        for channel in self:
            channel.event_count = len(channel.event_ids)
            channel.visit_count = len(channel.visit_ids)
            channel.lead_count = len(channel.lead_ids)

    @api.depends(
        "lead_ids",
        "lead_ids.type",
        "lead_ids.stage_id",
        "lead_ids.expected_revenue",
        "ad_cost",
    )
    def _compute_roi(self):
        for channel in self:
            leads = channel.lead_ids
            opportunities = leads.filtered(lambda lead: lead.type == "opportunity")
            won = opportunities.filtered(
                lambda lead: lead.stage_id and lead.stage_id.is_won
            )
            won_amount = sum(won.mapped("expected_revenue"))
            lead_count = len(leads)
            cost = channel.ad_cost or 0.0
            channel.opportunity_count = len(opportunities)
            channel.won_count = len(won)
            channel.won_amount = won_amount
            channel.conversion_rate = (
                (len(won) / lead_count * 100.0) if lead_count else 0.0
            )
            channel.cost_per_lead = (cost / lead_count) if lead_count and cost else 0.0
            channel.roi = (
                ((won_amount - cost) / cost * 100.0) if cost > 0 else 0.0
            )

    def assign_lead(self, lead):
        """Assign team/owner according to channel configuration."""
        self.ensure_one()
        if not lead:
            return False

        values = {}
        if self.team_id:
            values["team_id"] = self.team_id.id

        if self.assignment_type == "fixed" and self.owner_id:
            values["user_id"] = self.owner_id.id
        elif self.assignment_type == "round_robin":
            members = self.member_ids.sorted(lambda user: user.id)
            if members:
                last_index = -1
                if self.last_assigned_user_id in members:
                    last_index = list(members).index(self.last_assigned_user_id)
                user = members[(last_index + 1) % len(members)]
                values["user_id"] = user.id
                self.sudo().write({"last_assigned_user_id": user.id})

        if values:
            lead.sudo().write(values)
        return lead.user_id

    def action_view_events(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Acquisition Events"),
            "res_model": "cn.lead.event",
            "view_mode": "list,form",
            "domain": [("channel_id", "=", self.id)],
            "context": {"default_channel_id": self.id},
        }

    def action_view_visits(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Visits"),
            "res_model": "cn.lead.visit",
            "view_mode": "list,form",
            "domain": [("channel_id", "=", self.id)],
            "context": {"default_channel_id": self.id},
        }

    def action_view_leads(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("CRM Leads"),
            "res_model": "crm.lead",
            "view_mode": "list,form",
            "domain": [("acquisition_channel_id", "=", self.id)],
            "context": {
                "default_acquisition_channel_id": self.id,
                "default_source_id": self.source_id.id,
                "default_medium_id": self.medium_id.id,
                "default_campaign_id": self.campaign_id.id,
            },
        }

    def action_open_poster(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_url",
            "url": "/cn_lead_center/poster/%s" % self.code,
            "target": "new",
        }

    @api.model
    def find_or_create_social_channel(self, platform):
        mapping = {
            "wechat_oa": ("wechat_oa", "cn_social_crm.utm_source_wechat_oa"),
            "wecom": ("wecom", "cn_social_crm.utm_source_wecom"),
        }
        channel_type, source_xml_id = mapping.get(platform, ("other", False))
        channel = self.sudo().search(
            [("channel_type", "=", channel_type)], limit=1
        )
        if channel:
            return channel

        source = False
        if source_xml_id:
            source = self.env.ref(source_xml_id, raise_if_not_found=False)
        return self.sudo().create(
            {
                "name": "WeChat Official Account"
                if channel_type == "wechat_oa"
                else "WeCom",
                "code": "social_%s" % channel_type,
                "channel_type": channel_type,
                "source_id": source.id if source else False,
                "assignment_type": "manual",
            }
        )
