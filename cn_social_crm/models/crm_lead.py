# -*- coding: utf-8 -*-
from odoo import fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    social_message_ids = fields.One2many(
        "cn.social.message",
        "lead_id",
        string="Social Messages",
    )
    social_message_count = fields.Integer(
        string="Social Message Count",
        compute="_compute_social_message_count",
    )

    def _compute_social_message_count(self):
        for lead in self:
            lead.social_message_count = len(lead.social_message_ids)

    def action_view_social_messages(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id(
            "cn_social_crm.action_cn_social_message"
        )
        action["domain"] = [("lead_id", "=", self.id)]
        action["context"] = {
            "default_lead_id": self.id,
        }
        return action
