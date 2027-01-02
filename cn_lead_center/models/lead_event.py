# -*- coding: utf-8 -*-
from markupsafe import Markup, escape

from odoo import _, api, fields, models


class LeadEvent(models.Model):
    _name = "cn.lead.event"
    _description = "Acquisition Event"
    _order = "received_at desc, id desc"
    _rec_name = "name"

    name = fields.Char(string="Summary", compute="_compute_name", store=True)
    channel_id = fields.Many2one(
        "cn.lead.channel", string="Channel", required=True, index=True
    )
    event_type = fields.Selection(
        [
            ("form_submit", "Form Submission"),
            ("visit", "Landing Visit"),
            ("scan", "QR Code Scan"),
            ("referral", "Referral"),
            ("api", "Platform API / Webhook"),
            ("social", "Social Message"),
            ("other", "Other"),
        ],
        string="Event Type",
        default="form_submit",
        required=True,
    )
    external_event_id = fields.Char(string="External Event ID", index=True)
    external_user_id = fields.Char(string="External User ID", index=True)
    customer_name = fields.Char(string="Customer Name")
    phone = fields.Char(string="Phone")
    email = fields.Char(string="Email")
    company = fields.Char(string="Company")
    content = fields.Text(string="Demand / Message")
    landing_url = fields.Char(string="Landing URL")
    referrer = fields.Char(string="Referrer")
    raw_payload = fields.Text(string="Raw Payload")

    status = fields.Selection(
        [
            ("received", "Received"),
            ("processed", "Processed"),
            ("ignored", "Ignored"),
            ("error", "Error"),
        ],
        string="Status",
        default="received",
        required=True,
        index=True,
    )
    error_message = fields.Text(string="Error Message")
    received_at = fields.Datetime(string="Received At", default=fields.Datetime.now)
    processed_at = fields.Datetime(string="Processed At")

    lead_id = fields.Many2one("crm.lead", string="CRM Lead", ondelete="set null", index=True)
    visit_id = fields.Many2one("cn.lead.visit", string="Visit", ondelete="set null")
    referral_id = fields.Many2one(
        "cn.lead.referral", string="Referral", ondelete="set null", index=True
    )
    adapter_id = fields.Many2one(
        "cn.lead.adapter", string="Inbound Adapter", ondelete="set null"
    )

    _sql_constraints = [
        (
            "external_event_uniq",
            "unique(channel_id, external_event_id)",
            "This event has already been processed.",
        )
    ]

    @api.depends("customer_name", "content", "event_type")
    def _compute_name(self):
        for event in self:
            if event.content:
                name = event.content.strip().replace("\n", " ")
            elif event.customer_name:
                name = event.customer_name
            else:
                name = dict(event._fields["event_type"].selection).get(
                    event.event_type, _("Acquisition Event")
                )
            event.name = name[:120]

    @api.model
    def _find_existing(self, channel, external_event_id):
        if not external_event_id:
            return self.browse()
        return self.sudo().search(
            [
                ("channel_id", "=", channel.id),
                ("external_event_id", "=", external_event_id),
            ],
            limit=1,
        )

    @api.model
    def receive_form(self, channel, data, raw_payload=""):
        data = dict(data or {})
        external_event_id = (data.get("event_id") or "").strip() or False
        existing = self._find_existing(channel, external_event_id)
        if existing:
            return existing, False

        phone = self.env["cn.lead.service"].normalize_phone(data.get("phone"))
        visit = self._register_visit(channel, data)
        referral = self.env["cn.lead.referral"].find_by_code(
            data.get("ref") or data.get("referral_code")
        )
        event = self.sudo().create(
            {
                "channel_id": channel.id,
                "event_type": "form_submit",
                "external_event_id": external_event_id,
                "external_user_id": data.get("external_user_id") or False,
                "customer_name": data.get("name") or False,
                "phone": phone or data.get("phone") or False,
                "email": (data.get("email") or "").strip() or False,
                "company": data.get("company") or False,
                "content": data.get("content") or False,
                "landing_url": data.get("landing_url") or False,
                "referrer": data.get("referrer") or False,
                "raw_payload": raw_payload or False,
                "visit_id": visit.id if visit else False,
                "referral_id": referral.id if referral else False,
                "status": "received",
            }
        )
        return self._process_event(event, channel, data, phone, referral, visit)

    @api.model
    def receive_external(self, adapter, payload, raw_payload=""):
        channel = adapter.channel_id
        data = self._normalize_external_payload(payload)
        external_event_id = data.get("event_id") or False
        existing = self._find_existing(channel, external_event_id)
        if existing:
            return existing, False

        phone = self.env["cn.lead.service"].normalize_phone(data.get("phone"))
        referral = self.env["cn.lead.referral"].find_by_code(
            data.get("ref") or data.get("referral_code")
        )
        event = self.sudo().create(
            {
                "channel_id": channel.id,
                "event_type": "api",
                "external_event_id": external_event_id,
                "external_user_id": data.get("external_user_id") or False,
                "customer_name": data.get("name") or False,
                "phone": phone or data.get("phone") or False,
                "email": data.get("email") or False,
                "company": data.get("company") or False,
                "content": data.get("content") or False,
                "landing_url": data.get("landing_url") or False,
                "raw_payload": raw_payload or False,
                "referral_id": referral.id if referral else False,
                "adapter_id": adapter.id,
                "status": "received",
            }
        )
        adapter.sudo().write({"last_received_at": fields.Datetime.now()})
        return self._process_event(event, channel, data, phone, referral, False)

    @api.model
    def _normalize_external_payload(self, payload):
        payload = payload if isinstance(payload, dict) else {}
        contact = payload.get("contact") if isinstance(payload.get("contact"), dict) else {}
        nested = payload.get("lead") if isinstance(payload.get("lead"), dict) else {}

        def first(*keys):
            for source in (payload, contact, nested):
                for key in keys:
                    value = source.get(key)
                    if value not in (None, ""):
                        return str(value).strip()
            return False

        content = first("content", "message", "demand", "remark", "description")
        name = first("name", "customer_name", "user_name", "nickname")
        company = first("company", "company_name", "enterprise_name")
        return {
            "event_id": first("event_id", "id", "msg_id", "message_id", "lead_id"),
            "external_user_id": first(
                "external_user_id", "openid", "userid", "user_id", "external_userid"
            ),
            "name": name,
            "phone": first("phone", "mobile", "telephone"),
            "email": first("email", "mail"),
            "company": company,
            "content": content,
            "landing_url": first("landing_url", "url", "page_url"),
            "referrer": first("referrer"),
            "ref": first("ref", "referral_code"),
        }

    def _register_visit(self, channel, data):
        visit_key = data.get("visit_key")
        if not visit_key:
            return self.env["cn.lead.visit"]
        return self.env["cn.lead.visit"].register_visit(
            channel,
            {
                "visit_key": visit_key,
                "landing_url": data.get("landing_url"),
                "referrer": data.get("referrer"),
                "utm_source": data.get("utm_source"),
                "utm_medium": data.get("utm_medium"),
                "utm_campaign": data.get("utm_campaign"),
                "utm_content": data.get("utm_content"),
                "utm_term": data.get("utm_term"),
            },
        )[0]

    def _process_event(self, event, channel, data, phone, referral, visit):
        lead_values = {
            "name": self._lead_name(data),
            "type": "lead",
            "contact_name": data.get("name") or False,
            "partner_name": data.get("company") or False,
            "phone": phone or data.get("phone") or False,
            "email_from": data.get("email") or False,
            "description": self._form_description(channel, data),
            "referral_id": referral.id if referral else False,
            "first_visit_id": visit.id if visit else False,
        }
        lead, created = self.env["cn.lead.service"].sudo().find_or_create_lead(
            lead_values,
            channel=channel,
            event=event,
            phone=phone,
            email=data.get("email"),
            external_user_id=data.get("external_user_id"),
            referral=referral,
            visit=visit,
        )
        event.write(
            {
                "lead_id": lead.id,
                "status": "processed",
                "processed_at": fields.Datetime.now(),
            }
        )
        return event, created

    @staticmethod
    def _lead_name(data):
        person = (data.get("name") or "").strip()
        company = (data.get("company") or "").strip()
        content_lines = (data.get("content") or "").strip().splitlines()
        demand = content_lines[0].strip() if content_lines else ""
        customer = " - ".join(part for part in (company, person) if part)

        if customer and demand:
            return ("%s - %s" % (customer, demand))[:180]
        if demand:
            return demand[:180]
        if customer:
            return customer[:180]
        return _("Inbound lead")

    def _form_description(self, channel, data):
        lines = [_("Channel: %s (%s)") % (channel.name, channel.code)]
        field_labels = [
            ("name", _("Customer")),
            ("company", _("Company")),
            ("phone", _("Phone")),
            ("email", _("Email")),
            ("referral_code", _("Referral Code")),
        ]
        for key, label in field_labels:
            value = data.get(key) or data.get("ref") if key == "referral_code" else data.get(key)
            if isinstance(value, str):
                value = value.strip()
            if value:
                lines.append(_("%s: %s") % (label, value))

        html_parts = [escape(line) for line in lines]
        if data.get("landing_url"):
            html_parts.append(
                escape(_("Landing: %s") % str(data["landing_url"])[:500])
            )
        if data.get("content"):
            html_parts.append(
                Markup("<br/>") + escape(str(data["content"]).strip())
            )
        return Markup("<br/>").join(html_parts)

    def action_view_lead(self):
        self.ensure_one()
        if not self.lead_id:
            return False
        return {
            "type": "ir.actions.act_window",
            "res_model": "crm.lead",
            "res_id": self.lead_id.id,
            "view_mode": "form",
            "target": "current",
        }
