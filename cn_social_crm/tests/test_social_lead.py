# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase


class TestSocialLead(TransactionCase):
    def test_text_message_creates_lead(self):
        message = self.env["cn.social.message"].create(
            {
                "platform": "wechat_oa",
                "external_message_id": "test-msg-001",
                "external_user_id": "openid-test",
                "msg_type": "text",
                "content": "Need a quotation for MES terminals",
            }
        )
        self.assertTrue(message._should_create_lead())
        lead = message._create_lead()
        self.assertEqual(message.lead_id, lead)
        self.assertEqual(lead.contact_name, "openid-test")
        self.assertIn("MES terminals", lead.description)

    def test_non_lead_event_is_ignored(self):
        message = self.env["cn.social.message"].create(
            {
                "platform": "wechat_oa",
                "external_message_id": "event-001",
                "msg_type": "event",
                "event": "CLICK",
                "event_key": "menu_key",
            }
        )
        self.assertFalse(message._should_create_lead())
