# -*- coding: utf-8 -*-
import re

from markupsafe import Markup, escape

from odoo import _, api, fields, models


class LeadService(models.AbstractModel):
    _name = "cn.lead.service"
    _description = "Lead Deduplication and Assignment Service"

    @api.model
    def normalize_phone(self, raw):
        if not raw:
            return False
        digits = re.sub(r"\D+", "", str(raw))
        if len(digits) == 13 and digits.startswith("86"):
            digits = digits[2:]
        if len(digits) == 11 and digits.startswith("1"):
            return digits
        return digits or False

    @api.model
    def extract_phone(self, text):
        if not text:
            return False
        match = re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", str(text))
        return match.group(0) if match else False

    @api.model
    def find_open_lead(self, phone=False, email=False, external_user_id=False, source_id=False):
        Lead = self.env["crm.lead"].sudo()
        base_domain = [("type", "=", "lead"), ("active", "=", True)]

        if phone:
            lead = Lead.search(
                base_domain + [("normalized_phone", "=", phone)],
                order="id desc",
                limit=1,
            )
            if lead:
                return lead

        if email:
            lead = Lead.search(
                base_domain + [("email_from", "ilike", email)],
                order="id desc",
                limit=1,
            )
            if lead:
                return lead

        if external_user_id and source_id:
            lead = Lead.search(
                base_domain
                + [
                    ("contact_name", "=", external_user_id),
                    ("source_id", "=", source_id),
                ],
                order="id desc",
                limit=1,
            )
            if lead:
                return lead
        return Lead.browse()

    @api.model
    def find_or_create_lead(
        self,
        values,
        channel=None,
        event=None,
        phone=False,
        email=False,
        external_user_id=False,
        source_id=False,
        merge_message=None,
        referral=None,
        visit=None,
    ):
        """Return ``(lead, created)`` and merge follow-up events into one lead."""
        Lead = self.env["crm.lead"].sudo()
        phone = phone or self.normalize_phone(values.get("phone"))
        email = email or values.get("email_from") or False

        existing = self.find_open_lead(
            phone=phone,
            email=email,
            external_user_id=external_user_id,
            source_id=source_id or (channel.source_id.id if channel and channel.source_id else False),
        )

        if existing:
            update_values = {}
            if phone and not existing.normalized_phone:
                update_values["normalized_phone"] = phone
            if values.get("phone") and not existing.phone:
                update_values["phone"] = values["phone"]
            if values.get("email_from") and not existing.email_from:
                update_values["email_from"] = values["email_from"]
            if values.get("contact_name") and not existing.contact_name:
                update_values["contact_name"] = values["contact_name"]
            if channel and not existing.acquisition_channel_id:
                update_values["acquisition_channel_id"] = channel.id
            if referral and not existing.referral_id:
                update_values["referral_id"] = referral.id
            if visit and not existing.first_visit_id:
                update_values["first_visit_id"] = visit.id
            if update_values:
                existing.write(update_values)

            if event:
                event.write({"lead_id": existing.id})
            if merge_message:
                existing.message_post(
                    body=Markup(
                        _("New acquisition message merged by lead center:<br/>%s")
                    )
                    % escape(merge_message),
                    subtype_xmlid="mail.mt_note",
                )
            return existing, False

        lead_values = dict(values)
        lead_values.update(
            {
                "type": "lead",
                "normalized_phone": phone,
                "first_touch_at": fields.Datetime.now(),
                "referral_id": referral.id if referral else False,
                "first_visit_id": visit.id if visit else False,
            }
        )
        if channel:
            lead_values.update(
                {
                    "acquisition_channel_id": channel.id,
                    "source_id": channel.source_id.id or lead_values.get("source_id"),
                    "medium_id": channel.medium_id.id or lead_values.get("medium_id"),
                    "campaign_id": channel.campaign_id.id
                    or lead_values.get("campaign_id"),
                }
            )

        lead = Lead.create(lead_values)
        if channel:
            channel.assign_lead(lead)
        if event:
            event.write({"lead_id": lead.id})
        return lead, True

    @api.model
    def find_or_create_social_lead(self, message, channel):
        content_phone = self.extract_phone(message.content)
        source_id = False
        if hasattr(message, "_source_xml_id"):
            source = self.env.ref(message._source_xml_id(), raise_if_not_found=False)
            source_id = source.id if source else False

        values = {
            "name": message._lead_name(),
            "type": "lead",
            "contact_name": message.external_user_id or False,
            "description": message._lead_description(),
            "phone": content_phone or False,
            "source_id": source_id,
        }
        merge_message = False
        if message.content:
            merge_message = "%s: %s" % (
                dict(message._fields["platform"].selection).get(message.platform),
                message.content,
            )

        return self.find_or_create_lead(
            values,
            channel=channel,
            phone=content_phone,
            external_user_id=message.external_user_id,
            source_id=source_id,
            merge_message=merge_message,
        )
