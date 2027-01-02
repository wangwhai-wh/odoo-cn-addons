# -*- coding: utf-8 -*-
import html
import json
import logging
import uuid
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

ALLOWED_FIELDS = {
    "event_id": 128,
    "external_user_id": 128,
    "name": 120,
    "phone": 40,
    "email": 160,
    "company": 160,
    "content": 4000,
    "visit_key": 128,
    "ref": 64,
    "referral_code": 64,
    "landing_url": 500,
    "referrer": 500,
    "utm_source": 128,
    "utm_medium": 128,
    "utm_campaign": 128,
    "utm_content": 128,
    "utm_term": 128,
}

TRACK_KEYS = {
    "visit_key",
    "landing_url",
    "referrer",
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_content",
    "utm_term",
}


class LeadCenterController(http.Controller):
    def _bind_service_user(self):
        if request.env and request.env.uid:
            return
        users = request.env["res.users"].sudo()
        user = users.env.ref("base.user_admin", raise_if_not_found=False)
        if not user or not user.active:
            user = users.search([("active", "=", True)], order="id", limit=1)
        if user:
            request.update_env(user=user, su=True)

    def _json(self, payload, status=200):
        return request.make_response(
            json.dumps(payload, ensure_ascii=False),
            headers=[("Content-Type", "application/json; charset=utf-8")],
            status=status,
        )

    def _channel(self, code):
        return (
            request.env["cn.lead.channel"]
            .sudo()
            .search([("code", "=", code), ("active", "=", True)], limit=1)
        )

    def _visitor_hash(self):
        return request.env["cn.lead.visit"].hash_visitor(
            request.httprequest.remote_addr,
            request.httprequest.user_agent.string if request.httprequest.user_agent else "",
        )

    def _register_request_visit(self, channel, visit_key, extra=None):
        args = request.httprequest.args
        values = {
            "visit_key": visit_key,
            "landing_url": request.httprequest.url,
            "referrer": request.httprequest.referrer or args.get("referrer"),
            "visitor_hash": self._visitor_hash(),
            "user_agent": request.httprequest.user_agent.string[:500]
            if request.httprequest.user_agent
            else False,
            "utm_source": args.get("utm_source"),
            "utm_medium": args.get("utm_medium"),
            "utm_campaign": args.get("utm_campaign"),
            "utm_content": args.get("utm_content"),
            "utm_term": args.get("utm_term"),
        }
        if extra:
            values.update(extra)
        return request.env["cn.lead.visit"].sudo().register_visit(channel, values)

    def _redirect_with_params(self, target, params):
        parsed = urlparse(target)
        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query.update({k: v for k, v in params.items() if v})
        new_query = urlencode(query)
        return urlunparse(
            (parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment)
        )

    @http.route(
        "/cn_lead_center/api/submit/<string:code>",
        type="http",
        auth="none",
        csrf=False,
        methods=["POST"],
    )
    def submit_form(self, code, **kwargs):
        self._bind_service_user()
        channel = self._channel(code)
        if not channel:
            return self._json({"status": "error", "message": "channel not found"}, 404)

        try:
            content_type = request.httprequest.content_type or ""
            if "application/json" in content_type:
                raw = request.httprequest.get_data(as_text=True) or "{}"
                source_data = json.loads(raw)
            else:
                raw = ""
                source_data = request.params
            if not isinstance(source_data, dict):
                raise ValueError("invalid payload")

            data = {}
            for key, max_length in ALLOWED_FIELDS.items():
                value = source_data.get(key)
                if value is None:
                    continue
                data[key] = str(value).strip()[:max_length]

            if not any(data.get(key) for key in ("phone", "email", "external_user_id", "content")):
                return self._json(
                    {"status": "error", "message": "at least one contact or demand field is required"},
                    400,
                )

            event, created = request.env["cn.lead.event"].sudo().receive_form(
                channel, data, raw_payload=raw
            )
            return self._json(
                {
                    "status": "success",
                    "created": created,
                    "event_id": event.id,
                    "lead_id": event.lead_id.id if event.lead_id else False,
                }
            )
        except Exception:  # pylint: disable=broad-except
            _logger.exception("Lead center form submission failed")
            return self._json({"status": "error", "message": "processing failed"}, 500)

    @http.route(
        "/cn_lead_center/track/<string:code>",
        type="http",
        auth="none",
        csrf=False,
        methods=["POST"],
    )
    def track_visit(self, code, **kwargs):
        self._bind_service_user()
        channel = self._channel(code)
        if not channel:
            return request.make_response("", status=404)
        try:
            raw = request.httprequest.get_data(as_text=True) or "{}"
            payload = json.loads(raw)
            visit_key = (payload.get("visit_key") or "").strip()
            if visit_key:
                values = {key: str(payload[key])[:500] for key in TRACK_KEYS if payload.get(key)}
                values["visitor_hash"] = self._visitor_hash()
                request.env["cn.lead.visit"].sudo().register_visit(channel, values)
        except Exception:  # pylint: disable=broad-except
            _logger.exception("Lead center visit tracking failed")
        return request.make_response("", status=204)

    @http.route(
        "/cn_lead_center/r/<string:code>",
        type="http",
        auth="none",
        methods=["GET"],
    )
    def track_redirect(self, code, **kwargs):
        self._bind_service_user()
        channel = self._channel(code)
        if not channel:
            return request.make_response("Channel not found", status=404)

        visit_key = request.httprequest.cookies.get("cn_vid_%s" % code) or uuid.uuid4().hex
        self._register_request_visit(channel, visit_key)
        args = dict(request.httprequest.args)
        args["vid"] = visit_key

        target = channel.target_url or "/cn_lead_center/demo/%s" % code
        if not channel.target_url:
            target = self._redirect_with_params(target, args)
        else:
            parsed = urlparse(target)
            if parsed.scheme not in ("http", "https"):
                target = "/cn_lead_center/demo/%s" % code
                target = self._redirect_with_params(target, args)
            else:
                target = self._redirect_with_params(target, args)

        response = request.redirect(target, code=302)
        response.set_cookie(
            "cn_vid_%s" % code,
            visit_key,
            max_age=60 * 60 * 24 * 90,
            httponly=True,
            samesite="Lax",
        )
        return response

    @http.route(
        "/cn_lead_center/ref/<string:code>",
        type="http",
        auth="none",
        methods=["GET"],
    )
    def referral_redirect(self, code, **kwargs):
        self._bind_service_user()
        referral = request.env["cn.lead.referral"].sudo().find_by_code(code)
        if not referral:
            return request.make_response("Referral code not found", status=404)

        channel = referral.channel_id
        if not channel:
            channel = request.env["cn.lead.channel"].sudo().search(
                [("code", "=", "website_demo"), ("active", "=", True)], limit=1
            ) or request.env["cn.lead.channel"].sudo().search(
                [("channel_type", "=", "website"), ("active", "=", True)], limit=1
            )
        if not channel:
            return request.make_response("Referral channel is not configured", status=404)

        visit_key = uuid.uuid4().hex
        self._register_request_visit(
            channel, visit_key, extra={"utm_source": "referral", "utm_content": referral.code}
        )
        params = dict(request.httprequest.args)
        params.update({"ref": referral.code, "vid": visit_key})
        target = self._redirect_with_params("/cn_lead_center/demo/%s" % channel.code, params)
        response = request.redirect(target, code=302)
        response.set_cookie(
            "cn_vid_%s" % channel.code,
            visit_key,
            max_age=60 * 60 * 24 * 90,
            httponly=True,
            samesite="Lax",
        )
        return response

    @http.route(
        "/cn_lead_center/poster/<string:code>",
        type="http",
        auth="none",
        methods=["GET"],
    )
    def poster_page(self, code, **kwargs):
        self._bind_service_user()
        channel = self._channel(code)
        if not channel:
            return request.make_response("Channel not found", status=404)

        base_url = request.httprequest.url_root.rstrip("/")
        track_url = "%s/cn_lead_center/r/%s" % (base_url, quote(channel.code))
        qr_url = "%s/report/barcode/QR/%s?width=320&height=320" % (
            base_url,
            quote(track_url, safe=""),
        )
        page = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>{html.escape(channel.poster_title or channel.name)}</title>
<style>
body{{margin:0;background:#eef0f6;font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif;display:flex;justify-content:center;padding:32px}}
.poster{{width:720px;min-height:960px;background:linear-gradient(160deg,#714b67,#3b2440);color:#fff;border-radius:28px;padding:72px 64px;box-sizing:border-box;display:flex;flex-direction:column;justify-content:space-between;box-shadow:0 24px 70px rgba(0,0,0,.25)}}
h1{{font-size:52px;line-height:1.2;margin:0 0 24px}} .sub{{font-size:24px;line-height:1.6;color:#f3e8f1}}
.bottom{{background:#fff;color:#2b2130;border-radius:22px;padding:34px;display:flex;gap:30px;align-items:center}}
img{{width:220px;height:220px;border:12px solid #fff;border-radius:16px;box-shadow:0 8px 24px rgba(0,0,0,.18)}}
.code{{font-size:22px;font-weight:700;margin-bottom:12px}} .hint{{font-size:18px;color:#666;line-height:1.5}}
@media print{{body{{padding:0;background:#fff}} .poster{{box-shadow:none;border-radius:0;width:100%;min-height:100vh}}}}
</style></head><body><div class="poster">
<div><h1>{html.escape(channel.poster_title or channel.name)}</h1>
<div class="sub">{html.escape(channel.poster_subtitle or "")}</div></div>
<div class="bottom"><img src="{qr_url}" alt="QR"/>
<div><div class="code">渠道码：{html.escape(channel.code)}</div>
<div class="hint">扫码提交需求，系统自动去重、分配销售并记录首次响应 SLA。</div></div>
</div></div></body></html>"""
        return request.make_response(page, headers=[("Content-Type", "text/html; charset=utf-8")])

    @http.route(
        "/cn_lead_center/webhook/<string:adapter_type>/<string:token>",
        type="http",
        auth="none",
        csrf=False,
        methods=["POST"],
    )
    def inbound_webhook(self, adapter_type, token, **kwargs):
        self._bind_service_user()
        adapter = (
            request.env["cn.lead.adapter"]
            .sudo()
            .search(
                [
                    ("adapter_type", "=", adapter_type),
                    ("token", "=", token),
                    ("active", "=", True),
                ],
                limit=1,
            )
        )
        if not adapter:
            return self._json({"status": "error", "message": "adapter not found"}, 404)

        raw = request.httprequest.get_data(as_text=True) or ""
        signature = request.httprequest.headers.get("X-Cn-Signature")
        if not adapter.verify_signature(raw, signature):
            return self._json({"status": "error", "message": "invalid signature"}, 401)

        try:
            content_type = request.httprequest.content_type or ""
            if "application/json" in content_type:
                payload = json.loads(raw or "{}")
            else:
                payload = dict(request.params)
            event, created = request.env["cn.lead.event"].sudo().receive_external(
                adapter, payload, raw_payload=raw
            )
            return self._json(
                {
                    "status": "success",
                    "created": created,
                    "event_id": event.id,
                    "lead_id": event.lead_id.id if event.lead_id else False,
                }
            )
        except Exception:  # pylint: disable=broad-except
            _logger.exception("Lead center webhook failed")
            return self._json({"status": "error", "message": "processing failed"}, 500)

    @http.route(
        "/cn_lead_center/demo/<string:code>",
        type="http",
        auth="none",
        methods=["GET"],
    )
    def demo_page(self, code, **kwargs):
        self._bind_service_user()
        channel = self._channel(code)
        if not channel:
            return request.make_response("Channel not found", status=404)

        safe_code = html.escape(channel.code)
        safe_name = html.escape(channel.name)
        page = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>{safe_name} - 获客表单演示</title>
  <style>
    body {{ font-family: -apple-system, "Segoe UI", "Microsoft YaHei", sans-serif; background:#f5f6fa; margin:0; padding:32px; }}
    .card {{ max-width:560px; margin:0 auto; background:#fff; border-radius:12px; padding:28px; box-shadow:0 8px 30px rgba(0,0,0,.08); }}
    h1 {{ font-size:22px; margin:0 0 6px; }}
    .sub {{ color:#666; margin-bottom:22px; font-size:13px; }}
    label {{ display:block; font-size:13px; margin:12px 0 6px; font-weight:600; }}
    input, textarea {{ width:100%; box-sizing:border-box; border:1px solid #d8dbe3; border-radius:8px; padding:10px; font-size:14px; }}
    textarea {{ min-height:96px; resize:vertical; }}
    button {{ margin-top:18px; width:100%; border:0; border-radius:8px; padding:12px; background:#714b67; color:#fff; font-size:15px; cursor:pointer; }}
    #result {{ margin-top:14px; font-size:13px; white-space:pre-wrap; }}
    .ok {{ color:#1a7f37; }} .err {{ color:#cf222e; }}
  </style>
</head>
<body>
  <div class="card">
    <h1>{safe_name}</h1>
    <div class="sub">渠道码：{safe_code}。提交后进入 Odoo CRM，自动归因访问、推荐关系并按手机号去重归并。</div>
    <form id="leadForm">
      <input type="hidden" name="visit_key" id="visitKey"/>
      <input type="hidden" name="ref" id="refCode"/>
      <label>姓名</label><input name="name" placeholder="客户姓名"/>
      <label>手机号</label><input name="phone" placeholder="11 位手机号"/>
      <label>公司</label><input name="company" placeholder="公司名称"/>
      <label>需求</label><textarea name="content" placeholder="例如：想了解 MES 扫码报工"></textarea>
      <button type="submit">提交咨询</button>
    </form>
    <div id="result"></div>
  </div>
  <script>
    const query = new URLSearchParams(location.search);
    let vid = query.get('vid') || localStorage.getItem('cn_vid_{safe_code}');
    if (!vid) {{ vid = (crypto.randomUUID ? crypto.randomUUID() : String(Date.now()) + Math.random()); }}
    localStorage.setItem('cn_vid_{safe_code}', vid);
    document.getElementById('visitKey').value = vid;
    document.getElementById('refCode').value = query.get('ref') || '';
    const attribution = {{
      visit_key: vid,
      landing_url: location.href,
      referrer: document.referrer,
      utm_source: query.get('utm_source') || '',
      utm_medium: query.get('utm_medium') || '',
      utm_campaign: query.get('utm_campaign') || '',
      utm_content: query.get('utm_content') || '',
      utm_term: query.get('utm_term') || ''
    }};
    fetch('/cn_lead_center/track/{safe_code}', {{
      method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify(attribution), keepalive:true
    }}).catch(() => {{}});
    document.getElementById('leadForm').addEventListener('submit', async function (e) {{
      e.preventDefault();
      const result = document.getElementById('result');
      const payload = Object.fromEntries(new FormData(e.target).entries());
      Object.assign(payload, attribution);
      payload.event_id = 'web-' + Date.now() + '-' + Math.random().toString(16).slice(2);
      result.className = '';
      result.textContent = '提交中...';
      try {{
        const resp = await fetch('/cn_lead_center/api/submit/{safe_code}', {{
          method: 'POST', headers: {{'Content-Type': 'application/json'}}, body: JSON.stringify(payload)
        }});
        const data = await resp.json();
        if (!resp.ok || data.status !== 'success') throw new Error(data.message || '提交失败');
        result.className = 'ok';
        result.textContent = (data.created ? '已创建新线索，ID=' : '已归并到已有线索，ID=') + data.lead_id;
        e.target.reset();
        document.getElementById('visitKey').value = vid;
        document.getElementById('refCode').value = query.get('ref') || '';
      }} catch (err) {{
        result.className = 'err';
        result.textContent = err.message;
      }}
    }});
  </script>
</body>
</html>"""
        return request.make_response(
            page, headers=[("Content-Type", "text/html; charset=utf-8")]
        )
