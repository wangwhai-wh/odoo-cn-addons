# -*- coding: utf-8 -*-
from odoo.tests.common import TransactionCase


class TestLeadCenter(TransactionCase):
    def setUp(self):
        super().setUp()
        self.admin = self.env.ref("base.user_admin")
        self.channel = self.env["cn.lead.channel"].create(
            {
                "name": "Website Test",
                "code": "website_test",
                "channel_type": "website",
                "assignment_type": "fixed",
                "owner_id": self.admin.id,
            }
        )

    def test_form_lead_is_assigned_and_duplicate_phone_merges(self):
        event_model = self.env["cn.lead.event"]
        event1, created1 = event_model.receive_form(
            self.channel,
            {
                "name": "Mr Wang",
                "phone": "139-0000-1234",
                "company": "Test Factory",
                "content": "Need MES scan reporting",
            },
        )
        self.assertTrue(created1)
        self.assertEqual(event1.status, "processed")
        lead = event1.lead_id
        self.assertEqual(lead.normalized_phone, "13900001234")
        self.assertEqual(lead.user_id, self.admin)
        self.assertEqual(lead.acquisition_channel_id, self.channel)

        event2, created2 = event_model.receive_form(
            self.channel,
            {
                "name": "Mr Wang",
                "phone": "13900001234",
                "content": "Ask about shift scheduling",
            },
        )
        self.assertFalse(created2)
        self.assertEqual(event2.lead_id, lead)
        self.assertEqual(lead.acquisition_event_count, 2)

    def test_external_event_id_is_idempotent(self):
        payload = {
            "event_id": "evt-001",
            "name": "Li",
            "phone": "13900005678",
            "content": "Need MES scheduling",
        }
        event1, created1 = self.env["cn.lead.event"].receive_form(self.channel, payload)
        self.assertTrue(created1)
        lead_id = event1.lead_id.id

        event2, created2 = self.env["cn.lead.event"].receive_form(self.channel, payload)
        self.assertFalse(created2)
        self.assertEqual(event2.id, event1.id)
        self.assertEqual(event2.lead_id.id, lead_id)
        self.assertEqual(
            self.env["crm.lead"].search_count([("normalized_phone", "=", "13900005678")]),
            1,
        )

    def test_social_messages_with_same_phone_merge(self):
        message_model = self.env["cn.social.message"]
        message1 = message_model.create(
            {
                "platform": "wechat_oa",
                "external_message_id": "social-merge-1",
                "external_user_id": "openid-wang",
                "msg_type": "text",
                "content": "王先生 13700008765 想了解MES扫码报工",
            }
        )
        lead1 = message1._create_lead()

        message2 = message_model.create(
            {
                "platform": "wechat_oa",
                "external_message_id": "social-merge-2",
                "external_user_id": "openid-wang",
                "msg_type": "text",
                "content": "还想咨询排班模块",
            }
        )
        lead2 = message2._create_lead()

        self.assertEqual(lead1, lead2)
        self.assertEqual(message1.lead_id, lead1)
        self.assertEqual(message2.lead_id, lead1)
        self.assertEqual(lead1.normalized_phone, "13700008765")

    def test_visit_referral_sla_response_and_reward(self):
        self.channel.write({"sla_minutes": 60})
        referral = self.env["cn.lead.referral"].create(
            {"name": "Referral Wang", "reward_amount": 88.0}
        )
        visit, created_visit = self.env["cn.lead.visit"].register_visit(
            self.channel,
            {
                "visit_key": "visit-phase2-1",
                "utm_source": "poster",
                "landing_url": "https://example.com/demo",
            },
        )
        self.assertTrue(created_visit)

        event, created = self.env["cn.lead.event"].receive_form(
            self.channel,
            {
                "event_id": "phase2-form-1",
                "name": "Zhao",
                "phone": "13600002233",
                "content": "Referral and SLA test",
                "visit_key": "visit-phase2-1",
                "ref": referral.code,
            },
        )
        self.assertTrue(created)
        lead = event.lead_id
        self.assertEqual(lead.first_visit_id, visit)
        self.assertEqual(lead.referral_id, referral)
        self.assertTrue(lead.sla_deadline)
        self.assertEqual(lead.sla_state, "pending")

        lead.message_post(
            body="Hello, sales response",
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
        )
        self.assertTrue(lead.first_response_at)
        self.assertEqual(lead.sla_state, "met")

        won_stage = self.env["crm.stage"].search([("is_won", "=", True)], limit=1)
        if not won_stage:
            won_stage = self.env["crm.stage"].create(
                {"name": "Won Test", "is_won": True}
            )
        lead.write({"stage_id": won_stage.id})
        reward = self.env["cn.lead.reward"].search([("lead_id", "=", lead.id)], limit=1)
        self.assertTrue(reward)
        self.assertEqual(reward.referral_id, referral)
        self.assertEqual(reward.amount, 88.0)
        self.assertEqual(reward.status, "pending")
        reward.action_approve()
        reward.action_mark_paid()
        self.assertEqual(reward.status, "paid")

    def test_generic_adapter_webhook_payload_is_idempotent(self):
        adapter = self.env["cn.lead.adapter"].create(
            {
                "name": "Generic Ad Lead",
                "adapter_type": "ad_generic",
                "channel_id": self.channel.id,
            }
        )
        payload = {
            "id": "ad-lead-001",
            "name": "Sun",
            "mobile": "13500003344",
            "company_name": "Ad Factory",
            "remark": "Need barcode traceability",
        }
        event1, created1 = self.env["cn.lead.event"].receive_external(
            adapter, payload, raw_payload="{}"
        )
        self.assertTrue(created1)
        self.assertEqual(event1.adapter_id, adapter)
        self.assertEqual(event1.event_type, "api")
        self.assertEqual(event1.lead_id.normalized_phone, "13500003344")

        event2, created2 = self.env["cn.lead.event"].receive_external(
            adapter, payload, raw_payload="{}"
        )
        self.assertFalse(created2)
        self.assertEqual(event2.id, event1.id)
