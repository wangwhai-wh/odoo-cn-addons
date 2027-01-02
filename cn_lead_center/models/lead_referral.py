# -*- coding: utf-8 -*-
import re
import secrets

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class LeadReferral(models.Model):
    _name = "cn.lead.referral"
    _description = "Customer Referral Program"
    _order = "id desc"

    name = fields.Char(string="Referrer Name", required=True)
    code = fields.Char(string="Referral Code", required=True, index=True)
    active = fields.Boolean(default=True)
    channel_id = fields.Many2one("cn.lead.channel", string="Referral Channel")
    phone = fields.Char(string="Referrer Phone")
    external_user_id = fields.Char(string="External User ID", index=True)
    note = fields.Text(string="Note")
    reward_amount = fields.Monetary(
        string="Reward per Won Lead",
        currency_field="currency_id",
        default=0.0,
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.company.currency_id.id,
    )
    lead_ids = fields.One2many("crm.lead", "referral_id", string="Referred Leads")
    reward_ids = fields.One2many("cn.lead.reward", "referral_id", string="Rewards")
    lead_count = fields.Integer(compute="_compute_counts")
    won_count = fields.Integer(compute="_compute_counts")
    reward_pending_count = fields.Integer(compute="_compute_counts")
    reward_paid_amount = fields.Monetary(
        string="Paid Reward Amount",
        currency_field="currency_id",
        compute="_compute_counts",
    )
    referral_url = fields.Char(string="Referral URL", compute="_compute_referral_url")

    _sql_constraints = [
        ("code_uniq", "unique(code)", "The referral code must be unique."),
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("code"):
                vals["code"] = self._generate_code(vals.get("name"))
        return super().create(vals_list)

    @api.model
    def _generate_code(self, name=False):
        prefix = "REF"
        if name:
            ascii_part = re.sub(r"[^A-Za-z0-9]", "", name).upper()[:4]
            if ascii_part:
                prefix = ascii_part
        return "%s-%s" % (prefix, secrets.token_hex(3).upper())

    @api.constrains("code")
    def _check_code(self):
        for referral in self:
            if referral.code and not re.match(r"^[A-Za-z0-9_-]{3,40}$", referral.code):
                raise ValidationError(
                    _("Referral code allows letters, digits, '-' and '_' (3-40 chars).")
                )

    @api.depends("lead_ids", "reward_ids", "reward_ids.status", "reward_ids.amount")
    def _compute_counts(self):
        for referral in self:
            won_leads = referral.lead_ids.filtered(
                lambda lead: lead.stage_id and lead.stage_id.is_won
            )
            paid_rewards = referral.reward_ids.filtered(lambda r: r.status == "paid")
            referral.lead_count = len(referral.lead_ids)
            referral.won_count = len(won_leads)
            referral.reward_pending_count = len(
                referral.reward_ids.filtered(lambda r: r.status in ("pending", "approved"))
            )
            referral.reward_paid_amount = sum(paid_rewards.mapped("amount"))

    @api.depends("code")
    def _compute_referral_url(self):
        base_url = (
            self.env["ir.config_parameter"].sudo().get_str("web.base.url")
            or "http://localhost:8069"
        ).rstrip("/")
        for referral in self:
            if referral.code:
                referral.referral_url = "%s/cn_lead_center/ref/%s" % (
                    base_url,
                    referral.code,
                )
            else:
                referral.referral_url = False

    @api.model
    def find_by_code(self, code):
        if not code:
            return self.browse()
        return self.sudo().search(
            [("code", "=", str(code).strip()), ("active", "=", True)], limit=1
        )

    def action_view_leads(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Referred Leads",
            "res_model": "crm.lead",
            "view_mode": "list,form",
            "domain": [("referral_id", "=", self.id)],
            "context": {"default_referral_id": self.id},
        }

    def action_view_rewards(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Referral Rewards",
            "res_model": "cn.lead.reward",
            "view_mode": "list,form",
            "domain": [("referral_id", "=", self.id)],
            "context": {"default_referral_id": self.id},
        }


class LeadReward(models.Model):
    _name = "cn.lead.reward"
    _description = "Referral Conversion Reward"
    _order = "id desc"

    referral_id = fields.Many2one(
        "cn.lead.referral", string="Referral", required=True, index=True, ondelete="cascade"
    )
    lead_id = fields.Many2one(
        "crm.lead", string="Won Lead", required=True, index=True, ondelete="restrict"
    )
    amount = fields.Monetary(
        string="Reward Amount", currency_field="currency_id", required=True
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.company.currency_id.id,
    )
    status = fields.Selection(
        [
            ("pending", "Pending Approval"),
            ("approved", "Approved"),
            ("paid", "Paid"),
            ("rejected", "Rejected"),
        ],
        string="Status",
        default="pending",
        required=True,
        index=True,
    )
    awarded_at = fields.Datetime(string="Conversion Time")
    approved_at = fields.Datetime(string="Approved At")
    paid_at = fields.Datetime(string="Paid At")
    note = fields.Text(string="Note")

    _sql_constraints = [
        ("lead_uniq", "unique(lead_id)", "A lead can generate only one referral reward.")
    ]

    def action_approve(self):
        self.write({"status": "approved", "approved_at": fields.Datetime.now()})
        return True

    def action_mark_paid(self):
        self.write({"status": "paid", "paid_at": fields.Datetime.now()})
        return True

    def action_reject(self):
        self.write({"status": "rejected"})
        return True
