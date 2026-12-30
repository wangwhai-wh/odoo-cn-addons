# -*- coding: utf-8 -*-
{
    'name': '微信 / 企业微信扫码登录与账号绑定 (cn_wechat_login)',
    'version': '20.0.1.3.0',
    'category': 'Technical/Security',
    'summary': '微信、企业微信扫码登录 Odoo；Odoo 账号与 OpenID/UserID 一对一绑定；登录与绑定全程留痕',
    'description': """
微信 / 企业微信扫码登录与账号绑定（cn_wechat_login）
====================================================

1. 扫码登录
   * 登录页提供「企业微信扫码」「微信扫码」两种入口，手机扫码确认后浏览器自动登录，无需输密码；
   * 二维码内容为微信开放平台 qrconnect / 企业微信 qrConnect 的授权链接，state 为一次性登录令牌（默认 5 分钟）；
   * 正式模式下微信渠道使用官方内嵌二维码（wxLogin.js，scope=snsapi_login，stylelite 新样式），页面即为微信「微信登录」标准样式；
   * 正式出码前按官方要求体检：回调地址须为 https、授权回调域须为已备案域名（不能是 IP）、AppID/AppSecret 须齐全，不合格直接给出原因不出码；
   * 浏览器轮询 /cn_wechat/status/<token>，确认后由服务端完成会话建立，前端只负责跳转。

2. 账号绑定
   * Odoo 用户与微信 OpenID / UnionID、企业微信 UserID 一对一绑定，同一身份只能绑一个账号；
   * 绑定入口在用户资料「微信/企业微信」页签：状态徽章显示已绑定/未绑定，提供「扫码绑定」「重新绑定」「解除绑定」；
   * 绑定完成后自动回到资料页，身份脱敏显示（前 4 后 4）；绑定目标默认是当前登录账号，管理员代绑需 base.group_system 且留痕。

3. 安全约束
   * 绑定与登录动作写 cn.wechat.binding.log：谁、哪个渠道、什么身份、来源 IP、时间，可审计；
   * 账号级开关「允许扫码登录」，财务等关键岗位可单独关闭，只保留密码 + 二次验证；
   * 可关闭「保留账号密码登录」，关闭后仅管理员仍可用密码登录，避免全员被锁在门外；
   * 演示模式仅用于内网验证流程，所有模拟登录都会在日志里标记，正式环境请用 OAuth 授权；
   * 演示模式只允许登录设置里指定的唯一「演示账号」（必须是普通操作工）：模拟页不列出用户列表，不接受前端指定 user_id，且只允许发起二维码的同一设备确认。

4. 配置
   * 设置 → 微信登录：AppID/AppSecret、CorpID/AgentId/Secret、回调前缀、二维码有效期、登录方式。

许可 LGPL-3，依赖 base + web，不依赖企业版模块。
    """,
    'author': 'wangwhai',
    'website': 'https://github.com/wangwhai-wh/odoo20-cn-addons',
    'license': 'LGPL-3',
    'depends': ['base', 'web'],
    'data': [
        'security/security.xml',
        'security/ir.access.csv',
        'views/res_users_views.xml',
        'views/session_views.xml',
        'views/log_views.xml',
        'views/menus.xml',
        'views/res_config_settings_views.xml',
        'views/login_templates.xml',
        'views/page_templates.xml',
        'data/ir_cron.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}
