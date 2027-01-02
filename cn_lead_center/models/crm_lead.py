# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    acquisition_channel_id = fields.Many2one(
        "cn.lead.channel", string="Acquisition Channel", index=True
    )
    acquisition_event_ids = fields.One2many(
        "cn.lead.event", "lead_id", string="Acquisition Events"
    )
    acquisition_event_count = fields.Integer(
        string="Acquisition Event Count",
        compute="_compute_acquisition_event_count",
    )
    normalized_phone = fields.Char(string="Normalized Phone", index=True)
    first_touch_at = fields.Datetime(string="First Touch At")
    first_visit_id = fields.Many2one(
        "cn.lead.visit", string="First Visit", ondelete="set null"
    )
    referral_id = fields.Many2one(
        "cn.lead.referral", string="Referral", index=True, ondelete="set null"
    )
    reward_ids = fields.One2many("cn.lead.reward", "lead_id", string="Referral Rewards")

    sla_deadline = fields.Datetime(string="First Response Deadline", index=True)
    first_response_at = fields.Datetime(string="First Response At")
    sla_overdue = fields.Boolean(string="SLA Overdue", default=False, index=True)
    sla_state = fields.Selection(
        [
            ("no_sla", "No SLA"),
            ("pending", "Pending"),
            ("met", "Met"),
            ("late", "Responded Late"),
            ("overdue", "Overdue"),
        ],
        string="SLA State",
        compute="_compute_sla_state",
        store=True,
    )

    @api.depends("acquisition_event_ids")
    def _compute_acquisition_event_count(self):
        for lead in self:
            lead.acquisition_event_count = len(lead.acquisition_event_ids)

    @api.depends(
        "sla_deadline",
        "first_response_at",
        "sla_overdue",
        "stage_id",
        "active",
    )
    def _compute_sla_state(self):
        now = fields.Datetime.now()
        for lead in self:
            if not lead.sla_deadline:
                lead.sla_state = "no_sla"
            elif lead.first_response_at:
                lead.sla_state = (
                    "met"
                    if lead.first_response_at <= lead.sla_deadline
                    else "late"
                )
            elif lead.sla_overdue or lead.sla_deadline < now:
                lead.sla_state = "overdue"
            else:
                lead.sla_state = "pending"

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            phone = self.env["cn.lead.service"].normalize_phone(vals.get("phone"))
            if phone:
                vals["normalized_phone"] = phone
            self._apply_sla_deadline(vals)
        return super().create(vals_list)

    def write(self, vals):
        if "phone" in vals:
            phone = self.env["cn.lead.service"].normalize_phone(vals.get("phone"))
            vals["normalized_phone"] = phone or False
        if vals.get("acquisition_channel_id") and "sla_deadline" not in vals:
            channel = self.env["cn.lead.channel"].browse(vals["acquisition_channel_id"])
            if channel.sla_minutes:
                for lead in self:
                    if not lead.sla_deadline:
                        vals["sla_deadline"] = fields.Datetime.now() + timedelta(
                            minutes=channel.sla_minutes
                        )
                        break
        result = super().write(vals)
        if "stage_id" in vals:
            self._ensure_referral_reward()
        return result

    @api.model
    def _apply_sla_deadline(self, vals):
        if vals.get("sla_deadline") or not vals.get("acquisition_channel_id"):
            return
        channel = self.env["cn.lead.channel"].browse(vals["acquisition_channel_id"])
        if channel.exists() and channel.sla_minutes:
            vals["sla_deadline"] = fields.Datetime.now() + timedelta(
                minutes=channel.sla_minutes
            )

    def message_post(self, **kwargs):
        message = super().message_post(**kwargs)
        if (
            kwargs.get("message_type") == "comment"
            and kwargs.get("subtype_xmlid") != "mail.mt_note"
            and not self.env.user.share
        ):
            pending = self.filtered(
                lambda lead: not lead.first_response_at and lead.active
            )
            if pending:
                pending.sudo().write(
                    {
                        "first_response_at": fields.Datetime.now(),
                        "sla_overdue": False,
                    }
                )
        return message

    @api.model
    def _cron_mark_sla_overdue(self):
        now = fields.Datetime.now()
        overdue = self.search(
            [
                ("type", "=", "lead"),
                ("active", "=", True),
                ("first_response_at", "=", False),
                ("sla_deadline", "!=", False),
                ("sla_deadline", "<", now),
                ("sla_overdue", "=", False),
            ]
        )
        if overdue:
            overdue.write({"sla_overdue": True})
        return len(overdue)

    def _ensure_referral_reward(self):
        Reward = self.env["cn.lead.reward"]
        for lead in self:
            if not (
                lead.referral_id
                and lead.stage_id
                and lead.stage_id.is_won
                and not lead.reward_ids
            ):
                continue
            Reward.sudo().create(
                {
                    "referral_id": lead.referral_id.id,
                    "lead_id": lead.id,
                    "amount": lead.referral_id.reward_amount or 0.0,
                    "status": "pending",
                    "awarded_at": fields.Datetime.now(),
                }
            )

    def action_view_acquisition_events(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "cn_lead_center.action_cn_lead_event"
        )
        action.update(
            {
                "domain": [("lead_id", "=", self.id)],
                "context": {
                    "default_lead_id": self.id,
                    "default_channel_id": self.acquisition_channel_id.id,
                },
            }
        )
        return action

    def action_view_first_visit(self):
        self.ensure_one()
        if not self.first_visit_id:
            return False
        return {
            "type": "ir.actions.act_window",
            "res_model": "cn.lead.visit",
            "res_id": self.first_visit_id.id,
            "view_mode": "form",
            "target": "current",
        }
