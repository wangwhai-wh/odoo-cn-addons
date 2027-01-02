# -*- coding: utf-8 -*-
import logging

from odoo import http
from odoo.http import request

from .wechat_crypto import (
    WeChatCallbackCrypto,
    parse_xml_dict,
    verify_plain_signature,
)

_logger = logging.getLogger(__name__)


class SocialCrmWebhookController(http.Controller):
    WEBHOOK_SUCCESS = "success"

    def _bind_service_user(self):
        """Bind the anonymous auth='none' request to an active internal user.

        Odoo 20's sudo() bypasses ACLs but intentionally leaves env.user
        empty. Mail/CRM ORM helpers and the transaction default environment
        still require a real user, so update the request environment itself.
        Signature verification happens before any inbound data is written.
        """
        if request.env and request.env.uid:
            return
        users = request.env["res.users"].sudo()
        user = users.env.ref("base.user_admin", raise_if_not_found=False)
        if not user or not user.active:
            user = users.search([("active", "=", True)], order="id", limit=1)
        if user:
            request.update_env(user=user, su=True)

    def _param(self, key, default=""):
        return (
            request.env["ir.config_parameter"]
            .sudo()
            .get_str(key, default)
            or default
        )

    def _text(self, body="", status=200):
        return request.make_response(
            body,
            headers=[("Content-Type", "text/plain; charset=utf-8")],
            status=status,
        )

    def _forbidden(self):
        return self._text("forbidden", 403)

    def _bad_request(self):
        return self._text("bad request", 400)

    @staticmethod
    def _message_values(platform, data, raw_xml):
        return {
            "platform": platform,
            "external_message_id": data.get("MsgId") or data.get("MsgID") or False,
            "external_user_id": data.get("FromUserName") or data.get("From") or False,
            "external_to": data.get("ToUserName") or data.get("AgentID") or False,
            "msg_type": data.get("MsgType") or False,
            "event": data.get("Event") or False,
            "event_key": data.get("EventKey") or False,
            "content": data.get("Content") or False,
            "raw_xml": raw_xml,
        }

    def _store(self, values):
        try:
            request.env["cn.social.message"].sudo().receive_inbound(values)
        except Exception:  # pylint: disable=broad-except
            # The model already persists processing errors. This catch is the
            # final boundary so the platform receives an acknowledgement.
            _logger.exception("Social webhook storage failed")

    @http.route(
        "/cn_social_crm/webhook/wechat_oa",
        type="http",
        auth="none",
        csrf=False,
        methods=["GET", "POST"],
    )
    def wechat_oa_webhook(self, **route_kwargs):
        self._bind_service_user()
        query = request.httprequest.args

        if request.httprequest.method == "GET":
            token = self._param("cn_social_crm.oa_token")
            if not token or not verify_plain_signature(
                token,
                query.get("timestamp"),
                query.get("nonce"),
                query.get("signature"),
            ):
                return self._forbidden()
            echostr = query.get("echostr")
            if not echostr:
                return self._bad_request()
            return self._text(echostr)

        token = self._param("cn_social_crm.oa_token")
        body = request.httprequest.get_data(as_text=True) or ""
        timestamp = query.get("timestamp")
        nonce = query.get("nonce")

        try:
            envelope = parse_xml_dict(body)
            encrypted = envelope.get("Encrypt")
            if encrypted:
                aes_key = self._param("cn_social_crm.oa_aes_key")
                receive_id = self._param("cn_wechat_login.wx_appid")
                crypto = WeChatCallbackCrypto(token, aes_key, receive_id)
                if not crypto.verify_signature(
                    query.get("msg_signature"), timestamp, nonce, encrypted
                ):
                    return self._forbidden()
                message_xml = crypto.decrypt(encrypted)
            else:
                if not verify_plain_signature(
                    token, timestamp, nonce, query.get("signature")
                ):
                    return self._forbidden()
                message_xml = body
            data = parse_xml_dict(message_xml)
        except Exception:  # pylint: disable=broad-except
            _logger.exception("Invalid WeChat Official Account callback")
            return self._bad_request()

        self._store(self._message_values("wechat_oa", data, message_xml))
        return self._text(self.WEBHOOK_SUCCESS)

    @http.route(
        "/cn_social_crm/webhook/wecom",
        type="http",
        auth="none",
        csrf=False,
        methods=["GET", "POST"],
    )
    def wecom_webhook(self, **route_kwargs):
        self._bind_service_user()
        query = request.httprequest.args
        token = self._param("cn_social_crm.wecom_token")
        aes_key = self._param("cn_social_crm.wecom_aes_key")
        receive_id = self._param("cn_wechat_login.wecom_corp_id")

        try:
            crypto = WeChatCallbackCrypto(token, aes_key, receive_id)
        except Exception:  # pylint: disable=broad-except
            _logger.exception("WeCom callback crypto is not configured correctly")
            return self._bad_request()

        if request.httprequest.method == "GET":
            echostr = query.get("echostr")
            if not echostr or not crypto.verify_signature(
                query.get("msg_signature"),
                query.get("timestamp"),
                query.get("nonce"),
                echostr,
            ):
                return self._forbidden()
            try:
                plain_echostr = crypto.decrypt(echostr)
            except Exception:  # pylint: disable=broad-except
                _logger.exception("WeCom URL verification decryption failed")
                return self._forbidden()
            return self._text(plain_echostr)

        body = request.httprequest.get_data(as_text=True) or ""
        try:
            envelope = parse_xml_dict(body)
            encrypted = envelope.get("Encrypt")
            if not encrypted or not crypto.verify_signature(
                query.get("msg_signature"),
                query.get("timestamp"),
                query.get("nonce"),
                encrypted,
            ):
                return self._forbidden()
            message_xml = crypto.decrypt(encrypted)
            data = parse_xml_dict(message_xml)
        except Exception:  # pylint: disable=broad-except
            _logger.exception("Invalid WeCom callback")
            return self._bad_request()

        self._store(self._message_values("wecom", data, message_xml))
        return self._text(self.WEBHOOK_SUCCESS)
