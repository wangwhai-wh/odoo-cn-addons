# cn_social_crm

Odoo 20 社交线索归集模块（第一期），用于替代当前无法安装的企业版 **Social Marketing** 中的基础线索接入能力。

## 已实现范围

- 微信公众号服务器回调：
  - GET URL 签名校验；
  - POST 明文/兼容模式消息接收；
  - 安全模式 `msg_signature + EncodingAESKey` 解密；
  - 文本消息、关注/扫码事件入库。
- 企业微信应用回调：
  - URL 验证；
  - AES 加密消息验签、解密和入库。
- 消息幂等：按 `platform + external_message_id` 建部分唯一索引，重复推送不重复建线索。
- CRM 联动：
  - 文本消息、关注、扫码事件可自动生成 `crm.lead`；
  - 线索来源分别标记为“微信公众号”“企业微信”；
  - 消息与线索双向关联，可从消息打开线索。
- 权限：销售可查看/新增/处理，销售经理可删除和管理。
- 中文翻译：`i18n/zh_CN.po`。

## 依赖

- `crm`
- `mail`
- `cn_wechat_login`

复用 `cn_wechat_login` 中已配置的：

- `cn_wechat_login.wx_appid`
- `cn_wechat_login.wx_secret`
- `cn_wechat_login.wecom_corp_id`
- `cn_wechat_login.wecom_secret`

本模块新增回调 Token 和 EncodingAESKey 配置。

## 回调地址

假设外部域名为 `https://crm.example.com`（微信平台要求可公网访问的受信任域名与有效证书，正式环境请替换为实际备案域名和证书）：

- 公众号：`https://你的域名/cn_social_crm/webhook/wechat_oa`
- 企业微信：`https://你的域名/cn_social_crm/webhook/wecom`

在 Odoo 中进入：**CRM → Social CRM → Social Integration Settings**，填写与微信公众平台/企业微信后台一致的 Token 和 EncodingAESKey。

## 生产安装（需维护窗口）

如果目标数据库尚未安装 `crm`，安装本模块会同时安装标准 CRM 及其依赖，并产生数据库结构变更。必须先备份并在维护窗口执行：

```bash
sudo -u odoo /opt/odoo20/venv/bin/python3 \
  /opt/odoo20/server/odoo-bin \
  -c /opt/odoo20/config/odoo.conf \
  -d odoo20 \
  -i crm,cn_social_crm \
  --stop-after-init

sudo systemctl restart odoo20
```

> 上述命令中的路径、服务名和数据库名请按实际部署环境替换。

## 验证

1. 在微信后台提交回调 URL，GET 验证应通过。
2. 向公众号发送文本，Odoo 的 **CRM → Social CRM → Inbound Messages** 应出现记录。
3. 自动创建线索开启时，应同时生成 CRM 线索。
4. 重复推送同一 `MsgId` 不应生成第二条消息或线索。
5. 企业微信回调使用官方后台的 URL 验证功能测试。

## 明确不做

- 不做个人微信 Hook、iPad 协议、自动群发外挂。
- 不绕过微信/企业微信/抖音/小红书的平台审核、频控或授权。
- 第一期不包含主动群发、朋友圈发布、抖音/小红书私信；这些需要单独的官方接口权限和适配器。

## 后续迭代

1. 微信客服/企业微信客户联系 API 与员工分配。
2. 回复消息、会话分配、跟进记录和超时提醒。
3. 抖音企业号/巨量引擎线索 Webhook。
4. 小红书广告线索导入。
5. 来源转化报表和渠道 ROI 看板。
