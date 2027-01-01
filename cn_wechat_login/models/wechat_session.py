# -*- coding: utf-8 -*-
import logging
import re
import secrets
from datetime import timedelta
from urllib.parse import quote

import psycopg2

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

WX_QR_URL = ('https://open.weixin.qq.com/connect/qrconnect?appid=%s&redirect_uri=%s'
             '&response_type=code&scope=snsapi_login&state=%s#wechat_redirect')
WECOM_QR_URL = ('https://open.work.weixin.qq.com/wwopen/sso/qrConnect?appid=%s&agentid=%s'
                '&redirect_uri=%s&state=%s')
CALLBACK_PATH = {'wechat': '/cn_wechat/oauth/wechat', 'wecom': '/cn_wechat/oauth/wecom'}


class CnWechatLoginSession(models.Model):
    _name = 'cn.wechat.login.session'
    _description = '微信 / 企业微信扫码登录会话'
    _order = 'create_date desc'
    _rec_name = 'token'

    token = fields.Char('会话令牌', default=lambda self: secrets.token_urlsafe(24),
                        readonly=True, index=True, copy=False)
    channel = fields.Selection([('wechat', '微信'), ('wecom', '企业微信')],
                               '渠道', required=True, readonly=True)
    purpose = fields.Selection([('login', '扫码登录'), ('bind', '账号绑定')],
                               '用途', default='login', required=True, readonly=True)
    state = fields.Selection([
        ('pending', '待扫码'),
        ('scanned', '已扫码待确认'),
        ('confirmed', '已确认'),
        ('used', '已登录'),
        ('expired', '已过期'),
        ('cancelled', '已取消'),
    ], '状态', default='pending', required=True, index=True, readonly=True)
    qr_payload = fields.Text('二维码内容', readonly=True)
    user_id = fields.Many2one('res.users', '登录用户', ondelete='cascade', readonly=True)
    bind_user_id = fields.Many2one('res.users', '绑定目标账号', ondelete='cascade', readonly=True)
    identity = fields.Char('扫码身份', readonly=True, help='微信 openid 或企业微信 userid')
    nickname = fields.Char('扫码人昵称', readonly=True)
    expires_at = fields.Datetime('有效期至', readonly=True)
    scanned_at = fields.Datetime('已扫码时间', readonly=True)
    confirmed_at = fields.Datetime('确认时间', readonly=True)
    used_at = fields.Datetime('完成登录时间', readonly=True)
    ip = fields.Char('来源 IP', readonly=True)
    user_agent = fields.Char('浏览器', readonly=True)
    demo = fields.Boolean('模拟扫码', readonly=True,
                          help='演示模式下确认的会话，日志会单独标记')

    # ------------------------------------------------------------------ 配置
    @api.model
    def _cfg(self):
        ICP = self.env['ir.config_parameter'].sudo()
        return {
            'wx_enabled': ICP.get_bool('cn_wechat_login.wx_enabled'),
            'wx_appid': ICP.get_str('cn_wechat_login.wx_appid', '') or '',
            'wx_secret': ICP.get_str('cn_wechat_login.wx_secret', '') or '',
            'wecom_enabled': ICP.get_bool('cn_wechat_login.wecom_enabled'),
            'wecom_corp_id': ICP.get_str('cn_wechat_login.wecom_corp_id', '') or '',
            'wecom_agent_id': ICP.get_str('cn_wechat_login.wecom_agent_id', '') or '',
            'wecom_secret': ICP.get_str('cn_wechat_login.wecom_secret', '') or '',
            'mode': ICP.get_str('cn_wechat_login.mode', 'oauth') or 'oauth',
            'password_login': ICP.get_bool('cn_wechat_login.password_login', True),
            'ttl': ICP.get_int('cn_wechat_login.ttl', 300) or 300,
            'base_url': (ICP.get_str('cn_wechat_login.base_url', '') or '').rstrip('/'),
            'demo_user_id': ICP.get_int('cn_wechat_login.demo_user_id', 0) or 0,
        }

    @api.model
    def _demo_user(self):
        """演示模式唯一允许登录的账号。

        演示模式的模拟手机页对公网可访问，如果能自由挑账号，等于任何知道链接的人
        都能以管理员身份登录（2026-12-30 安全整改）。因此这里只认配置里指定的
        一个普通操作工账号，且管理员账号一律拒绝。
        """
        uid = self._cfg().get('demo_user_id') or 0
        empty = self.env['res.users'].sudo().browse()
        if not uid:
            return empty
        user = self.env['res.users'].sudo().browse(int(uid)).exists()
        if not user or not user.active or not user.wechat_login_allowed:
            return empty
        if user.has_group('base.group_system') or user.has_group('base.group_erp_manager'):
            _logger.warning('演示账号 %s 属于管理权限组，拒绝用于演示登录', user.login)
            return empty
        return user

    @api.model
    def _login_page_config(self):
        cfg = self._cfg()
        return {
            'enabled': cfg['wx_enabled'] or cfg['wecom_enabled'],
            'wechat': cfg['wx_enabled'] and bool(cfg['wx_appid']),
            'wecom': cfg['wecom_enabled'] and bool(cfg['wecom_corp_id']),
            'demo': cfg['mode'] == 'demo' and bool(self._demo_user()),
            'mode': cfg['mode'],
            'appid': cfg['wx_appid'],
            'password_login': cfg['password_login'],
            'ttl': cfg['ttl'],
        }

    @api.model
    def _base_url(self):
        cfg = self._cfg()
        return cfg['base_url'] or self.env['ir.config_parameter'].sudo().get_str('web.base.url', '') or ''

    @api.model
    def _callback_url(self, channel):
        base = self._base_url().rstrip('/')
        return (base + CALLBACK_PATH[channel]) if base else ''

    @api.model
    def _oauth_problems(self, cfg, channel='wechat'):
        """按微信开放平台 / 企业微信的硬性要求体检配置，返回未通过项。

        依据《网站应用微信登录开发指南》：
        - 站点须 https（授权回调地址走 https）；
        - 授权回调域须为开放平台里填写的**已备案域名**，不能是 IP；
        - AppID / AppSecret 须为已审核通过的网站应用凭据。
        """
        problems = []
        base = cfg['base_url'] or self.env['ir.config_parameter'].sudo().get_str('web.base.url', '')
        if not base:
            problems.append('未配置「对外访问地址」，无法生成回调地址。')
            return problems
        if not base.lower().startswith('https://'):
            problems.append('回调地址必须是 https：微信开放平台与企业微信都不接受 http 回调。')
        host = base.split('://', 1)[-1].split('/', 1)[0].split(':', 1)[0]
        if re.match(r'^\d+\.\d+\.\d+\.\d+$', host):
            problems.append('「%s」是 IP 地址，微信要求授权回调域为已备案域名（如 erp.example.com），'
                            'IP 无法在开放平台填写。' % host)
        if cfg['mode'] == 'oauth':
            if channel == 'wechat' and not (cfg['wx_appid'] and cfg['wx_secret']):
                problems.append('微信 AppID / AppSecret 未填写完整（需已审核通过的网站应用凭据）。')
            if channel == 'wecom' and not (cfg['wecom_corp_id'] and cfg['wecom_agent_id']
                                           and cfg['wecom_secret']):
                problems.append('企业微信 CorpID / AgentId / Secret 未填写完整。')
        return problems

    # ------------------------------------------------------------ 会话生命周期
    @api.model
    def create_session(self, channel, purpose='login', bind_user=None,
                       demo=None, ip=None, user_agent=None):
        if channel not in ('wechat', 'wecom'):
            raise UserError('不支持的登录渠道。')
        cfg = self._cfg()
        if demo is None:
            demo = cfg['mode'] == 'demo'
        if demo and not self._demo_user():
            raise UserError('演示模式尚未指定可用的演示账号（须为普通操作工，'
                            '管理员账号不能用于演示），请到「设置 → 微信登录 → 登录方式」里选择后再试。')
        if not demo:
            problems = self._oauth_problems(cfg, channel)
            if problems:
                raise UserError('正式（OAuth）模式暂时无法出码：\n· ' + '\n· '.join(problems) +
                                '\n请到「设置 → 微信登录」修正；内网无凭据验证请先把登录方式切到演示模式。')
        ttl = cfg['ttl'] if cfg['ttl'] > 0 else 300
        vals = {
            'channel': channel,
            'purpose': purpose,
            'demo': bool(demo),
            'expires_at': fields.Datetime.now() + timedelta(seconds=ttl),
            'ip': (ip or '')[:64],
            'user_agent': (user_agent or '')[:200],
        }
        if bind_user:
            vals['bind_user_id'] = bind_user.id
        sess = self.sudo().create(vals)
        sess.qr_payload = sess._build_payload(cfg)
        return sess

    def _build_payload(self, cfg):
        self.ensure_one()
        base = self._base_url()
        if self.demo:
            # 演示：二维码指向模拟手机页，方便内网把整条链路跑通
            path = '/cn_wechat/mobile/%s' % self.token
            return (base + path) if base else path
        callback = base + CALLBACK_PATH[self.channel]
        if self.channel == 'wechat':
            return WX_QR_URL % (cfg['wx_appid'], quote(callback, safe=''), self.token)
        return WECOM_QR_URL % (cfg['wecom_corp_id'], cfg['wecom_agent_id'],
                               quote(callback, safe=''), self.token)

    def _is_expired(self):
        self.ensure_one()
        return bool(self.expires_at and self.expires_at < fields.Datetime.now())

    def _touch_expired(self):
        for rec in self:
            if rec.state in ('pending', 'scanned') and rec._is_expired():
                rec.write({'state': 'expired'})

    def action_scan(self, identity=False, nickname=False):
        self.ensure_one()
        if self.state != 'pending':
            return False
        if self._is_expired():
            self.write({'state': 'expired'})
            return False
        self.write({
            'state': 'scanned',
            'identity': identity or self.identity,
            'nickname': nickname or self.nickname,
            'scanned_at': fields.Datetime.now(),
        })
        return True

    def action_confirm(self, user):
        """确认身份：登录 → 记登录用户；绑定 → 把身份写到该账号上。"""
        self.ensure_one()
        if self.state not in ('pending', 'scanned'):
            raise UserError('该二维码已失效，请刷新后重新扫码。')
        if self._is_expired():
            self.write({'state': 'expired'})
            raise UserError('二维码已过期，请刷新后重新扫码。')
        user = user.sudo()
        Log = self.env['cn.wechat.binding.log'].sudo()
        if self.purpose == 'bind':
            old = user.wechat_openid if self.channel == 'wechat' else user.wecom_userid
            user.write(self._bind_values(user))
            self.write({'state': 'confirmed', 'confirmed_at': fields.Datetime.now(),
                        'bind_user_id': user.id})
            note = self.nickname or ''
            if old and old != self.identity:
                note = '%s（覆盖原绑定 %s…）' % (note, old[:4])
            operator = self.env.user
            if operator and operator.id != user.id:
                note = ('%s，' % note if note else '') + '由 %s 代操作' % operator.name
            Log._log(user, self.channel, 'bind', self.identity,
                     ip=self.ip, session=self, note=note)
            return True
        if not user.wechat_login_allowed:
            Log._log(user, self.channel, 'login_fail', self.identity,
                     ip=self.ip, session=self, note='该账号已关闭扫码登录')
            raise UserError('该账号已关闭扫码登录，请联系管理员。')
        self.write({'state': 'confirmed', 'confirmed_at': fields.Datetime.now(),
                    'user_id': user.id})
        return True

    def _bind_values(self, user):
        """绑定前的唯一性校验：一个身份只能绑一个账号。

        微信要同时校验 openid 与 unionid：同一个人在不同 appid 下 openid 不同、
        unionid 相同，只校验 openid 会让同一个微信绑到两个 Odoo 账号，
        之后扫码登录按 unionid 回退匹配就会命中谁都不确定的多个账号。
        """
        channel = self.channel
        label = '微信' if channel == 'wechat' else '企业微信'
        identity = self.identity
        if not identity:
            raise UserError('未取到扫码身份，绑定失败。')
        unionid = self.env.context.get('unionid') or False
        Users = self.env['res.users'].sudo()

        def _conflict(field, value, what):
            other = Users.search([(field, '=', value), ('id', '!=', user.id)], limit=1)
            if other:
                raise UserError('该%s已绑定到账号「%s」（%s），请先在那边解绑，再绑定到当前账号。'
                                % (label, other.name, what))
            return other

        if channel == 'wechat':
            _conflict('wechat_openid', identity, '同一 OpenID')
            if unionid:
                _conflict('wechat_unionid', unionid, '同一微信 UnionID，多为同一人在不同应用下的另一个 OpenID')
        else:
            _conflict('wecom_userid', identity, '同一份企业微信账号')

        now = fields.Datetime.now()
        if channel == 'wechat':
            return {
                'wechat_openid': identity,
                'wechat_unionid': unionid or False,
                'wechat_nickname': self.nickname or False,
                'wechat_bound_at': now,
            }
        return {
            'wecom_userid': identity,
            'wecom_name': self.nickname or False,
            'wecom_bound_at': now,
        }

    def _transition_state(self, new_state, allowed_states, mark_used=False):
        """原子条件状态迁移：抢到返回 True，否则（已被并发迁移）返回 False。

        用带旧状态条件的 UPDATE ... RETURNING 代替“先 search 再 write”，避免
        并发轮询/多端同时消费同一会话时，输家在 UPDATE 上抛序列化错误并污染
        整个请求事务。并发更新异常用保存点接住并按“未抢到”处理。
        """
        self.ensure_one()
        allowed = tuple(allowed_states)
        if not allowed:
            return False
        sets = ['state = %s', 'write_date = NOW()', 'write_uid = %s']
        params = [new_state, self.env.uid]
        if mark_used:
            sets.append('used_at = NOW()')
        placeholders = ','.join(['%s'] * len(allowed))
        sql = (
            'UPDATE {table} SET {sets} '
            'WHERE id = %s AND state IN ({states}) RETURNING id'
        ).format(
            table=self._table,
            sets=', '.join(sets),
            states=placeholders,
        )
        params += [self.id] + list(allowed)
        try:
            with self.env.cr.savepoint():
                self.env.cr.execute(sql, params)
                return self.env.cr.fetchone() is not None
        except psycopg2.errors.TransactionRollbackError:
            # 40001 序列化失败 / 40P01 死锁等：回滚到保存点，交由上层按失败处理
            _logger.warning(
                '扫码会话状态并发迁移失败 id=%s -> %s，按未抢到处理',
                self.id, new_state, exc_info=True)
            return False

    @api.model
    def _consume_login_token(self, token, user):
        """给 res.users._check_credentials 用：一次性令牌，消费即作废。"""
        if not token:
            return False
        sess = self.sudo().search([
            ('token', '=', token),
            ('purpose', '=', 'login'),
            ('state', '=', 'confirmed'),
            ('user_id', '=', user.id),
        ], limit=1)
        if not sess:
            return False
        if sess._is_expired():
            sess._transition_state('expired', ('confirmed', 'pending', 'scanned'))
            return False
        if not sess._transition_state('used', ('confirmed',), mark_used=True):
            # 已被并发请求消费，或状态刚被改变：本次认证按令牌无效处理。
            return False
        sess.invalidate_recordset()
        return sess

    @api.model
    def _cron_expire_sessions(self):
        stale = self.sudo().search([
            ('state', 'in', ('pending', 'scanned')),
            ('expires_at', '<', fields.Datetime.now()),
        ])
        if stale:
            stale.write({'state': 'expired'})
            _logger.info('微信扫码会话过期清理：%s 条', len(stale))
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state in ('pending', 'scanned'):
                rec.write({'state': 'cancelled'})
