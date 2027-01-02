# cn_lead_center

Odoo 20 统一获客中心，依赖 `crm`、`utm`、`mail` 和 `cn_social_crm`。当前版本：`20.0.1.1.0`。

## 功能范围

### 第一期：线索归集与分配

- 获客渠道与追踪码：官网、公众号、企业微信、线下活动、转介绍和广告渠道。
- UTM 来源、媒介、活动、销售团队配置。
- 固定负责人和销售轮询分配。
- 公开演示页、JSON 提交 API、外部事件 ID 幂等和原始报文留痕。
- 手机号、邮箱、社交 OpenID + 来源去重；重复咨询归并到同一条未关闭线索。
- 与 `cn_social_crm` 联动：公众号 / 企业微信后续消息按手机号或社交身份归并。
- CRM 线索详情展示获客事件、首次访问、推荐关系和 SLA 信息。
- 销售可查看 / 新增 / 处理，销售经理可管理渠道、适配器、推荐关系和报表。

### 第二期：追踪、SLA、推荐、Webhook 与 ROI

- 渠道短链 `/r/<code>`：记录访问、写 Cookie、保留 UTM 参数并 302 跳转。
- 海报页 `/poster/<code>`：使用 Odoo 条码路由生成二维码，可直接浏览器打印。
- 前端埋点接口 `POST /track/<code>`：接收访问键、落地页、来源页和 UTM 参数。
- 推荐短链 `/ref/<referral_code>`：记录推荐访问并跳转到渠道演示页。
- 推荐人、推荐码、推荐访问 / 线索 / 赢单 / 奖励金额统计。
- 线索赢单后生成待审核奖励；支持审核通过、标记已发放和驳回。
- 首次响应 SLA：按渠道 SLA 分钟数生成截止时间；销售发出非备注评论后记录响应时间。
- 每 10 分钟运行定时任务，将超时未响应线索标记为 overdue；提供分配看板。
- 通用入站 Webhook：`/webhook/<adapter_type>/<token>`，支持 JSON / 表单报文、事件幂等和可选 HMAC 签名。
- 渠道累计线索、商机、赢单、收入、广告成本、转化率、单线索成本和 ROI 字段及图表 / 透视视图。

## 公开接口

### 演示落地页

```text
GET /cn_lead_center/demo/<channel_code>
```

### 表单 / JSON 提交

```text
POST /cn_lead_center/api/submit/<channel_code>
Content-Type: application/json
```

允许字段：`event_id`、`external_user_id`、`name`、`phone`、`email`、`company`、`content`、`visit_key`、`ref`、`referral_code`、`landing_url`、`referrer`、`utm_source`、`utm_medium`、`utm_campaign`、`utm_content`、`utm_term`。

### 访问与推荐

```text
GET  /cn_lead_center/r/<channel_code>
POST /cn_lead_center/track/<channel_code>
GET  /cn_lead_center/ref/<referral_code>
GET  /cn_lead_center/poster/<channel_code>
```

### 通用 Webhook

```text
POST /cn_lead_center/webhook/<adapter_type>/<token>
X-Cn-Signature: sha256=<HMAC_SHA256(raw_body, secret)>
```

通用归一化字段包括 `id/event_id/msg_id`、`name/customer_name/user_name`、`mobile/phone`、`email`、`company_name`、`remark/content`、`openid/userid` 等。

> 签名密钥为空时，当前实现把高熵 URL Token 作为能力令牌；公网部署建议配置 HMAC 密钥，并在 Nginx 层增加 HTTPS、限流和 WAF。

## 自动化与隔离环境验证

在 Odoo 20 隔离库 `cn_social_crm_test`、临时端口 `8079` 执行：

```bash
-u cn_lead_center --test-enable --test-tags=cn_lead_center
```

结果：5 个测试全部通过，`0 failed, 0 error(s)`。

已通过 HTTP / XML-RPC 冒烟：

- 渠道短链、海报页、推荐短链跳转正常。
- JSON 表单首次创建线索，推荐码和首次访问正确归因。
- 销售评论后 SLA 状态为 `met`。
- 线索标记赢单后生成 `pending` 推荐奖励。
- 通用签名 Webhook 首次创建事件 / 线索，重复事件 ID 重放不新增。

## 边界与后续接入

- 企业微信客服、巨量 / 抖音广告、官网客服等平台目前是**通用 Webhook 与字段归一化骨架**，尚未实现各平台 OAuth、access token、消息加解密、定时拉取、广告转化回传和错误重试队列。
- SLA 当前提供截止时间、状态、超时标记、看板和定时任务；尚未实现邮件、企业微信、短信或活动提醒。
- ROI 当前是渠道累计字段和图表 / 透视视图，尚未按日期、活动、销售团队或广告消耗流水做时间切片。
- 海报是可打印 HTML 页面，不是服务端生成的 PNG/PDF 文件。
- 不做个人微信 Hook、协议抓取、购买手机号、未授权数据导入或多级分销返利。
- 不直接生成销售订单、生产单或 MES 工单；线索仍需销售确认后转化。

## 生产部署注意

- 禁止直接在生产库未经备份和维护窗口升级。
- 公网域名应启用 HTTPS；`web.base.url` 应配置为实际对外地址，否则二维码和 Webhook URL 会使用本机地址。
- 推荐奖励仅记录状态，不构成自动付款、个税处理或传销层级关系；实际发放需财务与法务复核。
