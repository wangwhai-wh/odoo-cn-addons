# -*- coding: utf-8 -*-
from markupsafe import Markup, escape

from odoo import _, models


class SocialMessageLeadCenter(models.Model):
    _inherit = "cn.social.message"

    def _create_lead(self):
        """Use the acquisition center's dedupe and assignment service."""
        self.ensure_one()
        channel = self.env["cn.lead.channel"].sudo().find_or_create_social_channel(
            self.platform
        )
        lead, _created = self.env["cn.lead.service"].sudo().find_or_create_social_lead(
            self, channel
        )
        self.lead_id = lead
        self.message_post(
            body=Markup(
                _("CRM lead linked by Lead Center: <a href='#id=%s&model=crm.lead'>%s</a>")
            )
            % (lead.id, escape(lead.display_name)),
            subtype_xmlid="mail.mt_note",
        )
        return lead
