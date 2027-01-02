# -*- coding: utf-8 -*-
import logging

from markupsafe import Markup, escape

from odoo import _, api, fields, models

_logger = logging.getLogger(__name__)


class SocialMessage(models.Model):
    _name = "cn.social.message"
    _inherit = ["mail.thread"]
    _description = "Inbound Social Message"
    _order = "received_at desc, id desc"
    _rec_name = "name"

    name = fields.Char(
        string="Summary",
        compute="_compute_name",
        store=True,
    )
    platform = fields.Selection(
        [
            ("wechat_oa", "WeChat Official Account"),
            ("wecom", "WeCom"),
        ],
        string="Platform",
        required=True,
        index=True,
    )
    direction = fields.Selection(
        [("inbound", "Inbound"), ("outbound", "Outbound")],
        string="Direction",
        default="inbound",
        required=True,
    )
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
    external_message_id = fields.Char(string="External Message ID", index=True)
    external_user_id = fields.Char(string="External User ID", index=True)
    external_to = fields.Char(string="Receiver Account")
    msg_type = fields.Char(string="Message Type")
    event = fields.Char(string="Event")
    event_key = fields.Char(string="Event Key")
    content = fields.Text(string="Content")
    raw_xml = fields.Text(string="Decrypted Payload")
    error_message = fields.Text(string="Error Message")
    received_at = fields.Datetime(string="Received At", default=fields.Datetime.now, index=True)
    processed_at = fields.Datetime(string="Processed At")

    partner_id = fields.Many2one("res.partner", string="Partner", ondelete="set null")
    lead_id = fields.Many2one("crm.lead", string="CRM Lead", ondelete="set null", index=True)

    @api.depends("content", "event", "msg_type", "event_key")
    def _compute_name(self):
        for record in self:
            if record.content:
                name = record.content.strip().replace("\n", " ")
            elif record.event:
                name = "%s: %s" % (record.event, record.event_key or record.msg_type or "")
            else:
                name = record.msg_type or _("Social message")
            record.name = name[:120]

    def init(self):
        self.env.cr.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS cn_social_message_uniq_external
            ON cn_social_message (platform, external_message_id)
            WHERE external_message_id IS NOT NULL
              AND external_message_id <> ''
            """
        )

    @api.model
    def receive_inbound(self, values):
        """Idempotently store a callback and create a lead when eligible.

        The controller is public (auth='none'), so all ORM operations here run
        through sudo(). Exceptions are caught and persisted where possible so
        the webhook can acknowledge the platform and avoid endless retries.
        """
        values = dict(values or {})
        message_id = (values.get("external_message_id") or "").strip()
        values["external_message_id"] = message_id or False
        values.setdefault("direction", "inbound")
        values.setdefault("status", "received")

        if message_id:
            existing = self.sudo().search(
                [
                    ("platform", "=", values.get("platform")),
                    ("external_message_id", "=", message_id),
                ],
                limit=1,
            )
            if existing:
                return existing

        try:
            with self.env.cr.savepoint():
                message = self.sudo().create(values)
                auto_lead = self.env["ir.config_parameter"].sudo().get_bool(
                    "cn_social_crm.auto_create_lead", True
                )
                if auto_lead and message._should_create_lead():
                    message._create_lead()
                message.status = "processed"
                message.processed_at = fields.Datetime.now()
            self.env.cr.commit()
            return message
        except Exception as exc:  # pylint: disable=broad-except
            _logger.exception("Failed to process social callback: %s", exc)
            self.env.cr.rollback()
            try:
                error_values = dict(values)
                error_values.update(
                    {
                        "status": "error",
                        "error_message": str(exc)[:4000],
                        "processed_at": fields.Datetime.now(),
                    }
                )
                error_message = self.sudo().create(error_values)
                self.env.cr.commit()
                return error_message
            except Exception:  # pylint: disable=broad-except
                _logger.exception("Failed to persist social callback error record")
                self.env.cr.rollback()
                return self.browse()

    def _should_create_lead(self):
        self.ensure_one()
        if self.lead_id:
            return False
        if self.msg_type == "text" and (self.content or "").strip():
            return True
        if self.msg_type == "event" and self.event in ("subscribe", "SCAN"):
            return True
        return False

    def _lead_name(self):
        self.ensure_one()
        if self.msg_type == "text":
            return (self.content or _("WeChat message")).strip().splitlines()[0][:180]
        if self.event == "subscribe":
            return _("New WeChat follower: %s") % (self.external_user_id or "")
        if self.event == "SCAN":
            return _("WeChat scan event: %s") % (self.event_key or self.external_user_id or "")
        return _("WeChat event: %s") % (self.event or self.msg_type or "")

    def _lead_description(self):
        self.ensure_one()
        lines = [
            _("Platform: %s") % dict(self._fields["platform"].selection).get(self.platform),
            _("External user: %s") % (self.external_user_id or ""),
            _("Receiver: %s") % (self.external_to or ""),
            _("Type/Event: %s / %s") % (self.msg_type or "", self.event or ""),
            _("Received at: %s") % (self.received_at or ""),
        ]
        if self.event_key:
            lines.append(_("Event key: %s") % self.event_key)
        if self.content:
            lines.extend(["", self.content])
        return "\n".join(lines)

    def _source_xml_id(self):
        self.ensure_one()
        if self.platform == "wecom":
            return "cn_social_crm.utm_source_wecom"
        return "cn_social_crm.utm_source_wechat_oa"

    def _create_lead(self):
        self.ensure_one()
        source = self.env.ref(self._source_xml_id(), raise_if_not_found=False)
        lead = self.env["crm.lead"].sudo().create(
            {
                "name": self._lead_name(),
                "type": "lead",
                "contact_name": self.external_user_id or False,
                "description": self._lead_description(),
                "source_id": source.id if source else False,
            }
        )
        self.lead_id = lead
        self.message_post(
            body=Markup(
                _("CRM lead created: <a href='#id=%s&model=crm.lead'>%s</a>")
            )
            % (lead.id, escape(lead.display_name)),
            subtype_xmlid="mail.mt_note",
        )
        return lead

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
