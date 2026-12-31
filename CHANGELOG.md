# 变更记录

## 2026-12-31 · v1.21.0 第二轮细节缺陷审计与修复

- `cn_payment_collection` 20.0.1.5.3：支付宝请求 `timestamp` 改用北京时间（服务器为 UTC，此前早 8 小时，网关会以时间戳非法拒单）。
- `cn_warehouse_qc` 20.0.1.0.1：周期盘点自动开单改用中国自然日（此前取 UTC 日期，00:00–08:00 会归到前一天或上一年）。
- `l10n_cn_plus` 20.0.1.1.2：期末结转向导与报表向导的默认日期改为用户时区（`context_today`），月初/年初 8 小时窗口不再落到上期。
- `cn_account_reconcile` 20.0.1.1.2：单据核对表日期列按用户时区取日（此前按 UTC 截断，凌晨单据显示早一天）。
- `mes_pipeline` 20.0.3.1.1：生产拣货单自动校验失败不再静默——记警告并在工单消息提示「可能仍为待处理、库存未扣减」；成品检验单建单失败记警告。
- `cn_vat_report` 20.0.1.1.2：多税种销售额分摊失败留存警告日志（行为仍退回均分，但可追溯）。
- 应用商店描述：11 个模块的 `description` 清掉未闭合的 `**`/反引号，并按中文全角宽度重算标题下划线，升级日志 RST 警告 10 条 → 0。
- 审计复检：引用层 13 项（xmlid/视图字段/按钮/菜单 action/domain/comodel/_order/group_by）、表达式层 4489 条、compute 依赖 167 个、38 个 cron、报表与邮件模板，修复后全部为 0。

## v1.20.1 — 修 sale_order_cost 毛利率显示放大 100 倍（2026-12-30）

- **现象**：销售订单表单「成本测算」里毛利率显示 `4444%`，正确值应为 44.44%（未税 1,800、成本 1,000、毛利 800）。
- **根因**：`margin_rate` 字段按百分数存储（`44.44` 即 44.44%，公司阈值 `min_margin_rate` 同为百分数口径），v1.19.1 给它加了 `widget="percentage"`；该 widget 按「小数 × 100」渲染，于是又放大 100 倍。
- **修复**：视图改回普通 Float 显示（去掉 widget）。字段口径、阈值比较、低毛利/亏本判定与消息文案一律不动；列表视图本来没加 widget，所以列表一直显示正确。
- **验证**：`-u sale_order_cost` 0 ERROR、服务 active，`get_view` 中 `margin_rate` 节点已无 percentage widget；同批订单毛利率 S00017 −20.0（亏本）、S00014 7.0（低毛利）、S00013 33.33（正常），与「毛利 ÷ 未税金额」手算一致。
- **口径**：Odoo 的 `percentage` widget 只适用于存小数的字段（0.4444 → 44.44%），存百分数的字段不能用，否则显示放大 100 倍。

## v1.20.0 — 并入 documents_community / sign_community 两个独立仓库（2026-12-30）

- **仓库合并**：独立仓库 `odoo-documents-community`（Documents 社区平替）与 `odoo-sign-community`（Sign 社区平替）整体并入本仓库，目录名与模块技术名对齐为 `documents_community`（20.0.1.3.1）、`sign_community`（20.0.1.1.1）。代码与合并前一致，只把 `__manifest__.py` 的 `website` 指向本仓库，并去掉单仓库才需要的 `.gitignore`、`README.rst` 与重复的 `LICENSE`（根目录已有一份）。
- **README**：模块表补两行（依赖与一句话说明）、目录结构与文档索引各补两处、快速安装的 `-i` 列表补两个模块；顺手校正三个已升级但没同步的版本号——`sale_order_cost` 20.0.1.0.1、`cn_cost_manufacturing` 20.0.1.0.1、`cn_purchase_flow` 20.0.1.0.2。
- **静态校验**：16 个 Python 文件编译通过、11 个 XML 解析通过、各模块 `zh_CN.po` 与 `.pot` 在位、模块内无旧仓库名残留引用。
- **边界**：两个原仓库未删除、保持现状；后续维护以本仓库为准，不再单独更新它们。

## v1.19.1 — 修复销售订单「成本测算」字段重叠（2026-12-30）

- **现象**：销售订单表单底部「成本测算」区块里 `¥1,000.00`、`¥800.00`、`¥0.00` 与毛利率数字互相压叠，成本状态徽章被裁成半个字。
- **根因**：该区块把 Bootstrap 栅格 `<div class="row"><div class="col-lg-3">` 塞进了 `<group>` 里。Odoo 的 group 渲染器自己按格子分配宽度，Bootstrap 栅格在里面不生效，每个 col 被压成极窄一列，字段宽度 100% 互相覆盖。
- **修复**：改回标准两列 group 结构（外层 `<group string="成本测算">` + 两个子 `<group>`），毛利率加 `widget="percentage"` 显示 `%`；订单行「毛利率」列改 `optional="hide"` 默认隐藏，避免订单行表格被撑出横向滚动。`sale_order_cost` 升 20.0.1.0.1。
- **验证（实库）**：`get_view(view_type='form')` 后 arch 中 `col-lg-` 残留 0 处、`sale_cost_summary` 分组 1 个、`widget="percentage"` 生效；`-u sale_order_cost` 日志 0 ERROR，服务 active。
- **口径**：表单里做多列布局一律用 `<group>` 嵌套或 `<div class="o_row">`，不要用 Bootstrap 的 `row` / `col-*`。

## v1.19.0 — 修复请购单/成本归集单表单被 chatter 挤成窄条（2026-12-30）

- **现象**：新建「采购请购单」时表体被压成左侧一条窄带，右侧顶出两张整宽的邮件/活动表格；窗口缩小和全屏都变形。`cn_cost_manufacturing` 的成本归集单同一写法，存在同样隐患。
- **根因**：视图里用的是旧写法 `<div class="oe_chatter">` 包 `message_follower_ids` + `activity_ids`。Odoo 20 已不再把 `div.oe_chatter` 识别为 chatter 容器，这两个 x2many 被当作普通字段渲染在 `<sheet>` 之外；表单渲染器是 flex 布局，于是 sheet 与这两张整宽表格并列，sheet 被挤到极窄。
- **修复**：两处都改成 Odoo 17+ 的官方元素 `<chatter/>`，字段由框架自行注入，不再手写 x2many。`cn_purchase_flow` 升 20.0.1.0.2，`cn_cost_manufacturing` 升 20.0.1.0.1。
- **验证（实库）**：`get_view(view_type='form')` 后 arch 中 `oe_chatter` 计数 0、`<chatter/>` 计数 1；`message_follower_ids` / `activity_ids` 不再出现在 chatter 之外；`-u cn_purchase_flow,cn_cost_manufacturing` 日志 0 ERROR，服务 active。
- **排查口径**：仓库里其余 13 个模块本来就用 `<chatter/>`，只有这两个是旧写法——以后新增表单视图统一用 `<chatter/>`，不要手写 `oe_chatter`。

## 文档补充 — cn_no_enterprise 演示数据与验收记录（2026-12-30）

- **实库写入 6 条演示记录**（生产单 `MO2026120012`）：扫码记录 58→61（OP01 下料合格过站 60 件、OP02 冲压合格过站 60 件、OP03 折弯无上岗证 `blocked` 被拦截）、首件确认 5→6（`FP2026120018`，判定 ok，厚度 2.98 / 孔距 148.2）、排班计划 3→4（2026-12-30 常白班 张敏，published）、采购请购 7→8（`PR/2026/0013`，铝棒 6061 φ80 × 200kg @ 22.5，合计 ¥4,500，draft 待审）。
- **踩坑**：`mes.shift.schedule` 有唯一约束 `date + shift_id + user_id + company_id`，同一天同一人同一班次不能重复排；造数脚本改为先探测已占用组合再插入。
- 模块 README 补「演示数据」与「替代入口逐项演示链路」，演示视频为竖版 1080×1920、约 40 秒。

## v1.18.0 — cn_no_enterprise 20.0.1.0.1 收全站企业版设置入口，改隐藏不删节点（2026-12-30）

- **覆盖面扩到 6 个设置页**：库存（质量 + 条码整块）、制造（工单扫码 + 质量 + MPS 区块）、会计（AvaTax、汇率自动更新、Intrastat、批量付款、SEPA 代扣、SEPA/ISO20022、发票 OCR、预算、QIF 导入）、采购（三单匹配）、产品（条码数据库）、销售（佣金、Amazon、Shopee）——共 16 个 `upgrade_boolean` 开关 + 2 个整块 + 1 个无 id 的 QIF 条目。
- **实现方式改为 `position="attributes"` + `invisible="1"`**：不再用 `replace` 删节点。删节点会让其它模块锚定同一节点的 xpath 报 `cannot be located in parent view`（v1.17.0 已踩过一次），隐藏属性既保留继承链又不改别人的视图。
- **替代入口扩到 4 个区块**：库存（扫码台 / 首件确认 / 不良品转库 / 盘点计划）、制造（扫码台 / 扫描记录 / 工序排产 / 排班计划）、会计（增值税申报 / 利润表新准则 / 资产负债表 / 业务单据-凭证核对 / 收款对账单）、采购（采购请购单 / 业务单据-凭证核对）。
- **验证（实库）**：16 个 setting + QIF + 2 个区块全部带上 `invisible="1"`（PASS）；4 个替代区块与 7 个替代 setting 均在合并视图里；全站“仍可见的企业版开关”计数为 0；`-u` 日志 0 ERROR，服务 active。
- 依赖补齐：`account`、`purchase`、`product`、`sale` 及自研 `cn_vat_report`、`l10n_cn_plus`、`cn_account_reconcile`、`cn_payment_collection`、`cn_purchase_flow`（替代按钮要引用它们的动作）。

## v1.17.0 — 新增 cn_no_enterprise（屏蔽企业版设置入口 + 自研替代，2026-12-30）

- **新模块 `cn_no_enterprise` 20.0.1.0.0**：社区版 `stock` / `mrp` 设置页里只对企业版有意义的入口统一收敛，并换成自研模块入口。
  - 库存设置：移除「质量」`quality_control` 与整块「条码」`barcode_setting_container`（条码扫描器 + 库存条形码数据库，两项都属企业版，整块移除避免留空标题）。
  - 制造设置：移除「工单扫码」`process_mrp_barcodes`、「质量」`quality_control_mrp`、只剩 MPS 的「计划」区块 `block[setting[@id='mrp_mps']]`。
  - 替代入口：扫码作业 → `mes_pipeline` 扫码台 / 扫码枪配置 / 扫描记录；质量检验 → `mes_pipeline` 首件确认 + `cn_warehouse_qc` 不良品转库 / 盘点计划；生产计划 → `mes_shift_planning` 工序排产 / 排班计划。
  - 不依赖任何企业版模块，只改设置页视图，卸载即恢复原样。
- **`cn_warehouse` 20.0.1.0.2**：把上一版临时加的设置页隐藏视图移交给 `cn_no_enterprise`（同一节点被两个模块先后 replace 会报 `cannot be located in parent view`），`data` 清空。
- **踩坑**：`//block[@title='Planning']` 被 Odoo 拒绝（可翻译属性不能做选择器），改用相对谓词；多个自研模块不要重复 replace 同一节点，移除逻辑集中在一个模块。
- **实库验收（2026-12-30）**：8 项断言全 PASS（库存质量/条码区块、制造工单扫码/质量/MPS 均不在合并视图；两个替代区块已插入且按钮解析到真实动作）；`-i cn_no_enterprise` 日志 0 ERROR，服务 active。

## v1.16.1 — cn_warehouse 20.0.1.0.1 隐藏库存设置企业版入口（2026-12-30）

## v1.16.0 — 扫码登录正式模式改官方内嵌二维码（cn_wechat_login 20.0.1.3.0，2026-12-30）

### 按《网站应用微信登录开发指南》接入

- **桌面端官方二维码**：正式模式微信渠道改用官方 `wxLogin.js` 内嵌二维码（`new WxLogin({self_redirect:true, appid, scope:'snsapi_login', redirect_uri:<UrlEncode>, state:<一次性令牌>, style:'black', stylelite:1})`），登录页即为微信「微信登录」标准样式，手机端是微信自己的「应用登录 / 确认登录」页。
- **接口补齐官方参数**：`/cn_wechat/session` 新增 `official / appid / redirect_uri`，前端据此切官方 iframe 或自绘二维码（企业微信仍用 qrConnect 自绘）。
- **出码前配置体检 `_oauth_problems()`**：正式模式下要求 `base_url` 为 https、非 IP 字面量（授权回调域必须是备案域名）、AppID+AppSecret（企业微信 CorpID/AgentId/Secret）齐全；不合格直接返回原因、不出码，避免拿错配置去扫。
- **设置页文案对齐官方口径**：对外访问地址须与开放平台「授权回调域」同域、必须 https 域名，IP / http / 自签证书均不可用。
- **验证（实库 2026-12-30）**：演示模式出码回归 PASS；`oauth + IP` 被拒并给出两条原因；`oauth + https 域名 + 假凭据` 放行且回调为 `https://erp.example.com/cn_wechat/oauth/wechat`；二维码内容 6 项官方参数全 PASS；浏览器实测登录页挂出官方 iframe（`login_type=jssdk&self_redirect=true&style=black&stylelite=1`），自绘二维码隐藏；测试后配置已复原。
- **边界**：真出码依赖开放平台侧——企业资质认证、网站应用审核通过后的 AppID/AppSecret、已备案域名 + 正式证书；内网 IP + 自签证书环境只能演示模式验证流程。

## v1.15.0 — 扫码登录演示模式越权修复（cn_wechat_login 20.0.1.2.0，2026-12-30）

### 安全（严重）

- **CWE-287 认证绕过 / CWE-639 越权**：演示模式的模拟手机页 `/cn_wechat/mobile/<token>`（`auth='public'`，链接在登录页公开）把内部用户整批渲染成单选列表，`/confirm` 又直接 `browse(int(user_id))` 后确认——匿名访问者可任选账号（含 Administrator）登录。
- **修复：服务端裁决 + 最小暴露**
  - 新增配置 `cn_wechat_login.demo_user_id`（设置 → 微信登录 → 演示账号）：演示模式只允许登录这一个账号；未配置时演示登录整体不可用，`create_session` 直接报错不出码。
  - `_demo_user()` 校验：账号须启用、允许扫码登录，且不属于 `base.group_system` / `base.group_erp_manager`，管理员账号一律拒绝并记 warning。
  - `mobile_page` 不再 `search` 用户：模板去掉 `users` 循环与 `name="user_id"` 单选，只渲染固定演示账号卡片。
  - `mobile_confirm` 不再读取前端 `user_id`：登录用配置的演示账号，绑定只认会话里的 `bind_user_id`；手工 POST `user_id=2` 无效。
  - 新增 `_demo_guard()`：请求来源 IP 与会话创建 IP 不一致（且非回环）直接 403，链接被转发到别的机器无法确认。
  - `_login_page_config()['demo']` 仅在「mode=demo 且存在可用演示账号」时为真。
- **实库回归（2026-12-30）**：模拟页无账号列表、无 `user_id` 单选、无 Administrator；恶意 POST `user_id=2` 后会话 `user_id=29`（李强）且日志记 `demo_login 李强`；把 `demo_user_id` 改为 2 时 `_demo_user()` 返回空且出码被拒；测试后 `web.base.url` / `base_url` 未被改写。
- **文档**：`docs/docs_cn_wechat_login_使用文档.md` 新增 9.7 第五轮记录，安全设计表与配置项表同步；清理历史内网地址。

## v1.14.0 — 生产计划与排班（mes_shift_planning 20.0.1.0.0，2026-12-30）

### 新模块 `mes_shift_planning`（depends mes_pipeline, mrp, mail）

- **班次 `mes.shift`**：开始/结束时刻、休息时长、跨天班（20:00 → 次日 08:00）、有效工时；`_bounds(day)` 按用户时区换算 UTC 起止。内置常白班 DAY8（8h）、白班 DAY12、夜班 NIGHT12（跨天 12h）。
- **排班 `mes.shift.schedule`**：日期 + 班次 + 岗位 + 上岗人员，草稿/已发布/已完成/已取消（chatter 跟踪）；自动算班次起止与工时，`task_ids` 承载当天排入工序并统计工序数、已排工时、负荷百分比；`unique(date, shift_id, user_id, company_id)` 保证同一人同班次唯一；`_get_or_create()` 排产时复用排班；已有人过站完成时禁止取消排班。
- **工序计划**：`mes.order.process` 扩展 `plan_date / plan_shift_id / plan_workstation_id / plan_user_id / plan_schedule_id / plan_hours / planned_start / planned_end`，以及 `actual_start / actual_end / delay_hours`；`plan_state` 五态（未排产·已排产·已延期·已完成·已跳过）。
- **扫码闭环**：扫码过站写 `state='done'` 时由本模块 `write()` 覆写自动回写实际开始/结束，**未修改 `mes_pipeline` 任何代码**；`action_reset` 复位时同步清空实际时间。
- **资质校验前移**：约束 `_check_plan_user_skill` 在写计划人员/计划日期时按上岗证校验，证过期或资质不含该工序直接拦下；口径与扫码台一致（无资质记录放行）。
- **排产向导 `mes.shift.assign.wizard`**：多选待加工序批量排产，按「岗位在岗 ∩ 资质覆盖 ∩ 证未过期」自动选人并取当日负荷最低者；两阶段校验——任一道不合格即整体不写库，返回「有 N 道工序不满足排产条件，本次未写入任何计划」；可选同时发布排班。
- **工单侧**：`plan_summary`（已排 / 总数）、`plan_start`、`plan_end`、`plan_late_count`；表单「排产」按钮一键带出本单待加工序。
- **界面**：制造 → Planning 下新增排班计划（列表/表单/日历/透视）、工序排产（列表/表单/搜索，延期行标红）、排班配置 → 班次；工单表单与工序明细补充计划与实际列。
- **权限**：新增用户组「生产计划员」`group_mes_planner`，挂 MES 权限体系，隐含内部用户。
- **实库验证（2026-12-30）**：27 岗位 / 5 操作工主数据下跑完整链路——3 条排班（含 1 条跨天夜班 20:00→次日 02:00）、5 道工序计划、2 道模拟过站（打磨提前 0.42h、清洗延期 2.17h）、2 类资质拦截（过期证、超授权工序）均整体回滚未留脏数据；工单摘要 4 / 27 与 1 / 27，负荷统计与手工核算一致。
- **边界**：同班次内多道工序均从班次起点起排，未做顺序串联；未联动设备/工位产能；排班「已完成」需手动收口；计划变更通知未接。

## v1.13.1 — 采购协同补丁（cn_purchase_flow 20.0.1.0.1，2026-12-27）

### 修复

- **转单回链回填**：`action_to_po` 生成采购订单时回填 `purchase.order.cn_purchase_request_id`，修复字段已声明但转单未赋值、采购订单侧反查请购单恒为空的问题；请购单与采购订单双向回链在位。
- **明细行权限**：请购明细行访问权限由只读放开为完整 CRUD，保证 Web 端新建请购单可增删行。
- **回归实测（库 odoo20，2026-12-27）**：草稿 / 已驳回 / 已审批 / 已转单四种状态齐全；内控三路径冻结拦截、warn 预警放行、block 阻止；闭环转单预付凭证借 1123 / 贷 1002.01 借贷平衡；服务 active，日志无新 ERROR。
- **已知边界**：一张请购单多次预付时只回链最后一张凭证；转单二次校验在 warn 策略下会重复写一条预警。

## v1.13.0 — 采购协同（cn_purchase_flow 2026-12-27）

### 新模块 `cn_purchase_flow 20.0.1.0.0`（depends purchase, account, l10n_cn_plus）

- **请购单 `cn.purchase.request`**：申请人 / 部门 / 建议供应商 / 协议编号 / 明细行；状态 draft → approved → rejected / converted；编号序列 PR/年/序号。
- **请购明细行 `cn.purchase.request.line`**：物料、数量、预估单价、金额（数量 × 单价）、需求日期、备注；金额按明细自动汇总。
- **供应商内控**：`res.partner` 扩展 `cn_supplier_blocked`（冻结）、`cn_control_policy`（仅警告 warn / 阻止 block）、`cn_control_note`；冻结供应商审批与转单直接拦截；信用额度复用原生 `credit_limit` 与已用信用 `credit`，超额时 warn 记 chatter 预警放行、block 抛错阻止下单。
- **转采购订单**：审批通过后按请购行生成标准 `purchase.order` 并回链，已转单禁止重复转单；`purchase.order` / `account.move` 扩展 `cn_purchase_request_id`。
- **预付款凭证**：填预付金额后生成凭证，借 1123 预付账款 / 贷银行存款（日记账默认科目）；兼容 `l10n_cn_plus` 凭证审核态，需他人审核后才过账，否则留草稿。
- **实库验证（<your-db>，2026-12-27）**：请购单 PR/2026/0005，两行 2×120 + 5×22 = 350；转采购订单 P00002，预付 300，凭证借 1123 / 贷 1002.01，借贷平衡；内控三路径——冻结拦截、超额 warn 留 1 条预警、超额 block 拦截，测试后供应商设置已还原；中文语言包 91 条译文成对、引号配对 BAD 0。
- **边界**：询价比价、补货规则自动触发、采购协议单据、价格表（复用原生 supplierinfo）、入库暂估（GRIR / 应付暂估）与到票冲抵链路留待后续。

## v1.12.0 — 制造成本归集分摊（cn_cost_manufacturing 2026-12-27）

### 新模块 `cn_cost_manufacturing 20.0.1.0.0`（depends account, stock, stock_account, mrp, mrp_account）

- **成本归集单 `cn.cost.order`**：关联 `mrp.production`，归集直接材料 / 直接人工 / 制造费用，状态 draft → colocated → posted；科目（原材料、生产成本、制造费用、库存商品、薪酬、制费来源）可在单上配置。
- **分摊行 `cn.cost.allocation`**：产品、数量、预计售价、售价价值（数量 × 售价）、分摊比例、分摊成本，尾差归入最后一行。
- **成本口径**：实际成本法；制造费用按工时占比分摊，无工时数据回落材料成本占比；联副产品按预计售价比例分摊；在制品期末简化不结转。
- **三段成本凭证**：成本归集 → 制费分摊结转 → 完工入库结转，凭证回链归集单；兼容 `l10n_cn_plus` 凭证审核态（他人审核后才过账，否则留草稿）。
- **实库验证（<your-db>，2026-12-27）**：材料 1000、人工 300、制费 200（合计 1500），主产品售价 1200、副产品售价 300，按售价比例 80%/20% 分摊 1200/300；三段凭证 MOVE 300/301/302，5001/5101 期末勾稽清零；中文语言包 96 条译文成对、引号配对 BAD 0。
- **边界**：材料归集取自已完成领料移动估价；人工 / 折旧与标准工资、折旧模块联动，以及真实工单领料→报工→完工取数待后续接入；标准成本差异、约当产量、跨工单批量分摊本期未实现。

## v1.11.0 — 销售成本毛利预警 + 单据-凭证核对闭环 + 往来账簿（2026-12-26）

### 新模块 `sale_order_cost 20.0.1.0.0`（depends sale_management）

- **行成本测算**：行成本 = 数量 × 单位成本；单位成本默认取产品标准成本（`standard_price`），可手工覆盖。
- **订单成本汇总**：订单成本 = Σ行成本 + 附加费用；附加费用 = 订单不含税金额 × 附加费用率。
- **毛利分析**：毛利 = 不含税金额 − 订单成本；毛利率 = 毛利 ÷ 不含税金额；全部按不含税金额计算，避免税费干扰。
- **成本状态三态**：`正常` / `低毛利` / `亏本`，列表与表单颜色标识；毛利率低于最低毛利率阈值标记低毛利（黄色）提醒复核。
- **亏本拦截**：订单亏本时普通销售人员不能确认订单；拥有「可忽略亏本拦截」权限的主管可放行。
- **参数配置**：最低毛利率、附加费用率、是否拦截亏本订单，按公司配置（`res.company` + 设置页透传）。
- **边界**：标准成本为 0 或未维护时行成本为 0、毛利偏高，需先维护产品标准成本；不含税金额为 0 时毛利率按 0 处理，不做除零；本模块为报价/下单环节的预计毛利测算，不是实际成本核算。
- **测试**：4 个单元测试 `0 failed / 0 error`（含无权限组拦截、有权限组放行、阈值重算、除零）。

### 新模块 `cn_account_reconcile 20.0.1.1.0`（depends account, stock, stock_account）

- **成套核对表**：在库存计价凭证、自研收款单、固定资产折旧凭证之上，补一张「业务单据 ↔ 会计凭证」核对表，解决单据与凭证对不上、找不到凭证的问题。
- **取数范围**：库存出入库单按 `stock.move` 汇总收发存金额并反查挂在 move 上的凭证；收款单（`cn.payment.receipt`）单据金额与已生成记账凭证核对；固定资产折旧凭证（`account.asset.line`）纳入核对；收款模块未安装时自动跳过收款类核对。
- **核对状态**：已核对一致 / 金额不符 / 仅草稿凭证 / 未出凭证；草稿凭证单独标注，不计入「已记账」核对口径。
- **汇总与穿透**：单据数、一致/不符/草稿/未出凭证数、单据合计、凭证合计、差异合计；按公司、期间、单据类型过滤，凭证号可穿透跳转。
- **口径**：库存单据金额取 `stock.move` 估价（`value`，缺省时按 数量 × 单价）；凭证金额取关联凭证借方合计；金额容差 0.01 元视为一致。
- **实库验证（<your-db>，2026-12-26）**：156 行（一致 113 / 草稿 12 / 未出凭证 31 / 不符 0），单据合计 1,170,946.22、凭证合计 1,049,884.72、差异 121,061.50。未出凭证行源于上游库存计价凭证链路尚未跑通（产品类别计价方法与存货/成本/差异科目映射主数据未配齐），属上游现状，非本模块缺陷；待自动凭证链路落地后核对状态才会出现「一致/不符」。

### `l10n_cn_plus` 往来账簿成套查询（复用现有报表向导，未新建模块）

- **试算平衡表 `trial_balance`**：按科目汇总期初 / 本期 / 期末借合计、贷合计与差额，`balanced` 判定差额是否为 0。
- **客商往来分类账 `partner_ledger`**：SQL 按 partner 分组，期初 balance、本期 debit/credit、期末 = 期初 + 本期借 − 本期贷，区分客户 / 供应商 / 往来单位，含 `include_zero` 零余额过滤与合计行。
- **模板修复**：新增分支最初用普通 `t-if` 打断了与总账分支 `t-else` 的条件链，非匹配类型落到总账分支导致 `KeyError: 'blocks'`；改为 `<t t-else="" t-if="...">` 形成 if/elif/elif/else 链后修复。
- **实库验证（<your-db>，2026-12-26）**：试算平衡期初 4,121,766.77、本期 6,510,422.28、期末 10,499,289.05，差额全 0、balanced；往来 2 客商（客户 30 笔 410,595.06、供应商 14 笔 96,230.00）合计 506,825.06、44 笔；五类 HTML 报表全部渲染正常，重启 HTTP 200、日志无新错误。

### 其他落地与边界

- **PDF 报表引擎**：远程补装 wkhtmltopdf 0.12.6.1（patched qt）+ 文泉驿正黑中文字体；`get_pdf_engine_state('wkhtmltopdf')` 返回 STATE=ok，标准 QWeb 报表可出 PDF 字节；`base_report_paper_muncher` 未装（商业引擎）。
- **已知问题（待主数据决策）**：资产负债表在演示账套不平（资产 3,287,995.06 vs 负债+权益 2,087,760.49）。根因两层：① BS 前缀映射只按中国准则 4 位编码写，未覆盖 Odoo 标准科目代码；② 损益类期末未结转本年利润，权益侧缺本年利润。需先决定：载入中国科目表，或增强归类兼容标准科目代码 / `account_type`；损益结转口径一并确定。
- **打包前项**：`cn_account_reconcile`、`l10n_cn_plus` 尚缺 i18n `account.pot` 与 `zh_CN.po`；功能冻结后用 `odoo-bin i18n export` 提取，源码 msgid 按惯例统一为英文、`.po` 承载中文。
- **未开发（后续模块）**：出入库自动凭证链路、制造成本归集分摊、采购协同、MRP 排产、委外闭环、专项成本、辅助核算与预算、项目工时、银企直联；CRM / HR / 移动端暂缓。

### 文档

三份指南各补一章：销售订单成本/毛利预警（`sale_order_cost`）、业务单据-凭证核对（`cn_account_reconcile`）、试算平衡表与客商往来分类账（`l10n_cn_plus`）；README 模块清单、目录结构、已验证范围同步更新。

## v1.10.0 — cn_website_seo 网站 SEO / AEO / GEO（2026-12-24）

### 新模块 `cn_website_seo 20.0.1.0.0`（depends website）

- **关键词库 `cn.seo.keyword`**：词的意图（品牌 / 品类 / 长尾 / 问答 / 地域）、优先级、月搜索量、是否面向生成式引擎、关联页面；`page_count` / `title_hits` / `coverage_rate` / `exposure_level`（已铺开 / 部分覆盖 / 待铺）全为计算字段；动作「按标题自动挂页」按页面标题与描述命中自动补齐 `page_ids`。
- **页面级 SEO / AEO / GEO 页签**（`website.page` 扩展）：主关键词、目标关键词、meta 关键词、H1、结构化数据类型、AI 问答目标、页面摘要、canonical、Sitemap 优先级与更新频率、备注；`_cn_analyze()` / `_cn_score()` 出 100 分制分数与问题清单，动作为 `action_seo_rescan()`。
- **评分口径**（原始加权 108 封顶）：标题 15 / 描述 15 / 主关键词 8 / 词进标题 7 / H1 10 / 可索引 10 / JSON-LD 10 / 图片 alt 10 / 正文 10 / Sitemap 5 / 内链 8。定位是内部排序口径，用于决定先改哪页，不等同搜索引擎排名。
- **全站体检 `cn.seo.audit` / `cn.seo.audit.line`**：批次记录体检页数、平均分、及格数（≥80）、待整改数；明细按分升序，`action_view_worst()` 直达最差页；同路径重复页面只体检内容最厚的一条。
- **结构化数据接进核心框架**：覆写 `website._prepare_jsonld_vals()` / `_get_jsonld_dict()`（`website/models/mixins.py` 已有此扩展点），输出 `@graph` = Organization（名称 / logo / 电话 / 邮箱 / 地址 / sameAs）+ WebSite + 当前页节点（可带 `mainEntity` 问答），**不额外插 `<script>`**，避免 head 里出现两段 JSON-LD。
- **robots.txt AI 策略**：`seo_templates.xml` 在核心 `//t[@id='robots_module_rules']` 之后插入 AI 段；三档策略「全部允许 / 选择性 / 全部屏蔽」，默认选择性 = 放行 OAI-SearchBot、ChatGPT-User、PerplexityBot、Claude-SearchBot、Claude-User、Googlebot、Bingbot、Baiduspider，屏蔽 GPTBot、CCBot、Google-Extended、Bytespider、anthropic-ai、meta-externalagent、Applebot-Extended；另可追加自定义规则。
- **llms.txt 生成**：`action_generate_llms_txt()` 按已发布页面生成（标题取组织名、同路径去重、附主要页面 / 常见问答 / 关键词三节），写入 `website.llms_txt`。
- **Sitemap 优先级**：覆写 `website._enumerate_pages()`，用页面上的 `seo_sitemap_priority` / `seo_sitemap_changefreq` 覆盖核心按 `view.priority/32` 的算法；`website.page.write()` 在相关字段变更时清掉核心以 `ir.attachment` 形式存在的 sitemap 缓存（`/sitemap-%`）。
- **爬虫抓取日志 `cn.seo.crawl.log`**：30 条 UA 规则识别机器人、跳过静态资源、只记机器人（真人 UA 不落库）；列表 / 图 / 透视三视图，可按状态归类筛 4xx 死链；「清理 90 天前记录」。
- **菜单**：网站 → 配置 → 「SEO / GEO 优化」（关键词库 / 全站体检 / 爬虫抓取日志），设置统一收拢到「网站 → 设置 → 跟踪与 SEO」。

### Odoo 20 适配与实现坑（均在实库定位后修好）

- **抓取日志只挂 `_dispatch` 会漏页面**：`website.page` 没有 controller，走 `router._serve_ir_http_fallback → ir.http._serve_fallback`，不经 `_dispatch`。改为同时挂 `_dispatch` 与 `_serve_fallback`；`_dispatch` 在 20 是 `@classmethod def _dispatch(cls, endpoint)`，写成 `(self, rule, args)` 会导致全站 500。
- **404 死链记不下来**：`_handle_error` 之后主事务回滚会带走日志；改为 `registry.cursor()` + `Environment(cr, SUPERUSER_ID, {})` 独立提交。
- **`website.page` 的 `website_id` 可能为 False**：核心演示页 `website_id=False` 也属于当前站点，所有域改为 `['|',('website_id','=',id),('website_id','=',False)]`，否则 JSON-LD、llms.txt、体检、自动挂页全漏页面。
- **sitemap HTTP 输出与直调不一致**：核心把 sitemap 渲染结果缓存成 `ir.attachment`（`/sitemap-<site>-<md5>/…xml`），改字段后必须失效缓存；同路径多页面时取 `seo_sitemap_priority` 更高者。
- **搜索视图 RelaxNG 校验失败**（报 `Invalid view`）：`<group>` 在 search view 只允许 name / colspan / rowspan / fill / height / width / color / invisible，不允许 `string` / `expand`，过滤分组提到 `<search>` 顶层。
- **`request.context` 在 20 已废弃**：改用 `request.env.context`。
- **后台「描述长度」与前台不一致**：`website_meta_*` 是可翻译字段，中文界面读 `zh_CN` 译文；演示数据按 `en_US` / `zh_CN` 双语写入。

### 实库验证（<your-db>，网站 `My Website`，`http://<your-host>:8069`）

- 安装 `Module cn_website_seo loaded in 5.87s`，重启后状态 active（服务名 `odoo20`）。
- `/robots.txt`：核心规则后跟 `# ---- cn_website_seo: AI / 生成式引擎爬虫策略（selective）----`，8 条 `Allow: /`、7 条 `Disallow: /`，再回到核心 `# custom`。
- `/contactus` JSON-LD：`@graph` 三节点（Organization 芜湖精工模具有限公司 / WebSite / ContactPage，`mainEntity` = Question「芜湖钣金加工怎么报价？多久出样？」+ acceptedAnswer），页面 head 只有一段 JSON-LD。
- `/sitemap.xml`：`/` priority 1.0 weekly、`/contactus` 0.8 monthly、`/privacy` 0.3 yearly。
- `/llms.txt`：761 字符，3 个主要页面（同路径去重）+ 2 条常见问答 + 6 个关键词。
- 页面体检：首页 85、联系页 90、隐私页 78、感谢页 49；全站批次「全站 SEO 体检（演示）」5 页均分 68.8（及格 2 / 待整改 3，关键词 6）。
- 关键词库 6 条：芜湖钣金加工 / 精密钣金件定制 / 芜湖钣金加工报价 / 精工模具 覆盖率 100%（已铺开），芜湖冲压件供应商 / 钣金加工厂怎么选 0%（待铺）。
- 抓取日志 13 条：Googlebot 3、Bingbot 1、Baiduspider 2（含 `/products/old-line` 404）、YisouSpider 1、GPTBot 1、OAI-SearchBot 1、PerplexityBot 1、ClaudeBot 1、Bytespider 1、SemrushBot 1；真人 UA 未落库。

### 文档

三份指南各补一章：技术文档第 13 章（架构 / 评分口径 / 四个前端扩展点 / 请求三段分流 / 实库口径）、使用指南第 8 章（安装升级 / 三项配置 / 上线验收命令 / 排错表）、用户指南第 11 章（关键词库 / 页签填写 / 体检 / llms.txt 与 robots / 看日志 / 提示处理）。

## v1.9.1 — cn_logistics 20.0.1.0.1 物流内控闸门加固 + 22 项全链路回归（2026-12-24）

### 缺陷修复

- **已送达不可直接取消**：此前「已送达」单据直接取消会在库存已出、单据作废之间造成账实不符。现在取消动作对 `delivered`/`received` 状态直接报错。
- **新增「退回线边」`action_return`**：从岗位线边库位反向调拨回发料库位，自动建反向内部拣货单（沿用「线边配送」作业类型 `LSP` 序列）并完工，发料库位与线边库位库存同时回冲，状态新增 `returned`（已退回线边）；退回后才允许取消或重置草稿。
- **成品超发拦截**：`action_create_picking` 之前新增 `_cn_check_fg_stock`，按发货库位 `stock.quant` 可用量校验，销售数量大于成品仓结存时直接拒绝「成品库存不足，不能发货：需 X，现有 Y」，不再静默出负库存。
- **重复动作防护**：重复配送、重复签收、重复发货均在动作前校验状态并抛 `UserError`，避免重复单据与重复扣减。
- **视图同步**：配送单 header 新增「退回线边」（`invisible="state != 'delivered'"`）；取消按钮排除 `received`/`cancel`/`delivered`；重置草稿仅对 `cancel`/`returned` 可见。

### 全链路回归 22 项（`mk_log_e2e.py`，实库 <your-db>，全 PASS）

1–4 BOM 展开 120kg、发料库位 180→60、线边 +120、`LS00006`/`LSP00004` 完工；5–8 重复配送拦截、签收成功、重复签收拦截、已签收不可取消；9–12 第二单 20kg 到线边、已送达取消拦截、退回线边库存回冲、退回后可取消；13–14 缺料 99,999kg 拦截且不生成出库单；15–17 成品超发 9,999 件拦截（单据仍草稿、出库单未完工）、复用销售订单 `FG/OUT`；18–22 发货后成品仓 29→23、重复发货拦截、客户签收留痕、已签收不可取消、`SH00005` ↔ `S00005` 双向追溯。

### 实库最终数据

配送单 5 张（`LS00003` 岗位11 半成品 30 件已签收、`LS00004` 缺料拦截已取消、`LS00005` 岗位02 铝棒 60kg 已签收、`LS00006` 岗位03 铝棒 120kg 已签收、`LS00007` 退回线边后取消）；发货单 4 张（`SH00001`/`SH00002`/`SH00003`/`SH00005`）全部已签收；结存：来料仓铝棒 60kg、成品仓 FA-100 23 件、线边仓合计 180。


## v1.9.0 — cn_logistics 物流管理（线边配送 + 发货留痕）（2026-12-24）

### 新模块 `cn_logistics 20.0.1.0.0`（depends base / stock / mrp / sale_stock / cn_warehouse / mes_pipeline）

- **工位线边库位**：`mes.workstation` 增加 `location_id`（线边库位）、`default_source_location_id`（默认领料库位，默认来料仓/来料入库）、`receiver_id`（岗位签收人）；安装钩子自动建「线边仓」根库位并给 27 个岗位各建一个线边库位，新建岗位自动补建。
- **线边物料配送 `cn.line.supply` / `cn.line.supply.line`**：选 MES 生产计划 + 配送工位，按 `mrp.bom` 与工单数量一键展开物料需求（含 `bom.line.uom_id` 单位换算），发料库位 → 工位线边库位。
  - **缺料拦截**：按发料库位 `stock.quant` 实存校验，不足直接拒绝并报「需 X，现有 Y」。
  - **执行配送**：自动建 `internal` 拣货单（作业类型「线边配送」，序列 `LSP`）、确认预占、写 `quantity + picked` 完工，实时扣减发料库位并增加线边库位。
  - 状态机 `草稿 → 已送达 → 已签收`，带配送人、计划配送日、实际送达时间、岗位签收时间、配送出库单与 chatter 全程留痕。
- **成品发货登记 `cn.shipment`**：必挂销售订单，自动取收货客户（`partner_shipping_id`）与 FG 发货仓；登记承运商、运单号、车牌、司机电话、件数、毛重、发货时间、签收人/电话/时间/结果（正常/部分/拒收）。
  - **成品发货对应销售单据**：优先复用 `sale_stock` 的 `FG/OUT` 拣货单（源库位＝成品仓/成品存放），无单时按 FG 发货类型补建（行带 `sale_line_id`）；确认发货即完工出库并回写订单发货状态。
- **报表**：线边配送列表（按工位/状态/计划/计划日分组）、发货登记透视（客户 × 承运商 × 件数/毛重）、工位线边库位一览。
- 菜单根「库存 → 物流管理」（线边物料配送 / 成品发货登记 / 工位线边库位）。

### 实库验证（<your-db>）

- 半成品仓 → 岗位11-总成装配 毛坯 30 件：`LS00003` 已签收，`LSP00002` 完工，线边结存 30。
- 来料仓 → 岗位02-冲压 铝棒 60 kg：`LS00005` 已签收，`LSP00003` 完工，线边结存 60。
- 缺料拦截：9,999 kg 需求被拒（需 9999.00 / 现有 240.00），单据取消留痕。
- 发货：S00001（芜湖示例客户 10 台）→ `SH00001` / `FG/OUT/00001` 完工，成品仓 59 → 49；S00002（苏州华越 8 台，顺丰）、S00003（合肥精工 12 台，德邦）均出库并签收；透视合计 12 件 / 79.80 kg。

### Odoo 20 适配要点

`mrp.bom.line` 只有 `uom_id`（无 `product_uom_id`）；新建拣货单需手动取 `sequence_id.next_by_id()`；完工必须 `quantity + picked=True`（含 `move.line`）；搜索视图分组过滤器不能包 `<group expand="1">`；`stock.picking` 已无 `warehouse_id`（从 `picking_type_id.warehouse_id` 取）；ACL 用 `ir.access` 新表。

## v1.8.0 — cn_warehouse_qc 盘点与不良品管理（2026-12-24）

### 新模块 `cn_warehouse_qc 20.0.1.0.0`（depends base / stock / cn_warehouse）

- **盘点计划 `cn.stock.count.plan`**：月度 / 季度 / 半年 / 临时四种类型，期间、盘点仓库或指定库位、盘点人与复核人；每日 cron 按周期自动开当期草稿单（同起始日不重复开单）。
- **盘点明细 `cn.stock.count.line`**：按库位 × 产品生成账面数量，录入盘点数量、差异原因（8 类）、复核数量，自动算差异数量与差异金额（数量 × 标准成本）。
- **人工复核校验**：状态机 `草稿→盘点中→待复核→(复核退回)→已复核`；同人不得既盘又复核、有差异必须选原因、复核数 ≠ 盘点数自动退回重盘；通过后按复核数在 `stock.quant` 盘点模式调账并写 chatter。
- **不良品仓 NC**：`待判定 / 退货待发 / 报废待批` 三个内部库位 + `报废销毁` 虚拟库位（`usage=inventory`）；四个作业类型 `收货 / 内部调拨 / 退供应商 / 发货`，自动补 `NC/IN、NC/INT、NC/RET、NC/OUT` 单号序列。
- **不良品转库向导**：任意内部库位 → 待判定/退货待发/报废待批，7 类不良原因，自动生成内部调拨单并完工。
- **不合格品退供应商向导**：选供应商、数量、退货原因、原收货单号，生成 `outgoing` 退货单直达 Vendors。
- **报废审批闸门**：继承 `stock.move`（Odoo 20 已无 `stock.scrap`），加报废原因分类、说明、审批人/审批时间、报废成本（数量 × 标准成本）；未审批完成工直接抛 `UserError`，不扣库存。
- **报表**：报废单列表（按未审批高亮）、报废追踪透视（原因/产品 × 库位/月份）、报废月度堆叠趋势（按原因分类，成本折线）；盘点差异分析透视（差异原因 × 库位 × 产品）。

### 实库验证（<your-db>）

- 盘点 CNPD/2026/0004：5 行明细、2 行差异（FA-100 −1 件 −120.00、铝棒 −2kg −44.00），三道校验全部按预期拦截，复核通过后库存调至 59 / 58。
- 不良品链：来料入库 → 待判定 5kg → 退货待发 3kg → NC/RET/00001 退供应商；待判定 2kg → 报废待批 → SCRAP/00040 审批后完工，报废成本 44.00。
- 报废趋势演示数据跨 2026-09 ~ 2026-12 四期，累计报废成本 764.00。

### Odoo 20 适配要点

`stock.scrap` / `stock.return.picking` / `stock.location.scrap_location` / `stock.move.product_uom`、`name` 均已移除；完工除 `quantity` 外还需 `picked=True`；ACL 改用 `ir.access` 新表；搜索视图不支持 `<group expand="0">`；`stock.move` 自定义视图需同时设 `priority` 与 `ir.actions.act_window.view` 显式绑定，否则回落原生视图。

## 2026-12-24 · v1.7.0 仓库拆分：来料仓 / 半成品仓 / 成品仓（cn_warehouse 20.0.1.0.0）
- 新增 `cn_warehouse` 20.0.1.0.0（LGPL-3，depends base/stock/mrp）：安装即在原 WH 之外铺出三个自有仓库，各自带独立存放库位，一个 WH 混放原材料/半成品/成品的问题就此拆开。
- 来料仓（RM）**两步收货**：供应商 → `来料仓/收货待检` →（`来料仓：来料入库` 作业）→ `来料仓/来料入库`；账上把「在检」与「可用」分成两个库位。
- 半成品仓（SFG）一步收货，存放库位 `半成品仓/半成品存放`；成品仓（FG）一步收货，存放库位 `成品仓/成品存放`，发货从成品存放出库。
- 三仓各保留 Odoo 原生四类作业类型并统一加中文前缀（`来料仓：收货 / 来料入库 / 内部调拨 / 发货 / 生产入库`，半成品仓、成品仓同构）；一步收发用不到的 Pick / Pack / Quality Control / Cross Dock / Pick Components / Store Finished Product 安装后自动停用，作业看板只剩 17 个活跃类型。
- 库位通过 `ir.model.data._update_xmlids()` 固定外部标识：`cn_warehouse.loc_rm_stock`（来料入库）、`loc_rm_input`（收货待检）、`loc_sfg_stock`（半成品存放）、`loc_fg_stock`（成品存放），仓库与作业类型也各有 `wh_*` / `pt_*`；`sync_layout(env)` 幂等，可反复执行对齐名称与落位。
- 实现坑位记一笔：改名必须 `with_context(active_test=False)` 检索库位——Odoo 建仓时会把 Quality Control / Pre-Production 等中间库位默认归档，`child_ids` 在 active_test 下直接过滤掉，导致改名静默失效。
- `mes_pipeline` 升 20.0.3.1.0（depends 追加 cn_warehouse）：MES 完工入库优先取 `cn_warehouse.pt_fg_manuf`，成品落 `成品仓/成品存放`；按 BOM 倒扣原材料改从 `来料仓/来料入库` 扣；`env.ref(..., raise_if_not_found=False)` 取不到时回落旧逻辑（WH/Stock），不影响未装新模块的库。
- 实库验证（`<your-db>`）：铝棒 6061 收货 200kg → 待检 200kg → 来料检合格转 180kg 入来料入库（20kg 留检）→ 毛坯 FB-100 80 件入半成品仓 → MES 工单 MO2026120013 完工 60 件 FA-100（BOM 1 件耗 2kg）→ 成品入成品仓并从 来料仓/来料入库 倒扣 120kg。结存：待检 20.00、来料入库 60.00、半成品 80.00、成品 60.00；按库位汇总 320.00、预留 20.00；完工拣货单 `FG/MO/00001` 状态 done，两条移动方向正确。
- 边界：跨仓搬运走各仓「内部调拨」，未建固定拉式路线；`mes.material.location` 仍是文本字段未关联 `stock.location`；原 WH 及其历史库存（FA-100 100 件）保留未清理。


## 2026-12-24 · v1.6.2 利润表比较列细化

- 增减率在比较期为负时不再输出失真百分比，改按「扭亏 / 减亏 / 增亏」表述；比较期为 0 或差额不足 0.005 仍打「—」
- 新增菜单「利润表（新准则·分析填列）」（`action_cn_report_income_new`），一步进入五类口径向导
- 明细口径复核：2026Q4 经营收入 156.62 万，同比 +10.30%、环比 +5.83%；经营利润 37.09 万，同比 +78.79%、环比 +123.28%

## 2026-12-24 · v1.6.1 利润表同比/环比 + 菜单加载顺序修复（l10n_cn_plus 20.0.1.1.0）

- 修 bug（干净库首次安装必现）：`views/cn_pl_line_views.xml` 排在 `views/cn_menus.xml` 之前加载，却用 `parent="menu_cn_config"` 挂菜单，抛 `ValueError: External ID not found in the system: l10n_cn_plus.menu_cn_config`，被包成 `ParseError ... cn_pl_line_views.xml:167`。升级模式下 xmlid 已存在，所以这个问题一直没暴露。现拆出 `views/cn_menus_tree.xml` 前置菜单骨架（`menu_cn_root / books / reports / close / config`），`cn_menus.xml` 只保留挂 `action_cn_*` 的子菜单，三个利润表菜单统一收到这里，`manifest.data` 中 `cn_menus_tree.xml` 排在第 4 位。全新库 `-i l10n_cn_plus` 验证：rc=0，19 个菜单、44 行行定义、日志无 ERROR。
- 新增「比较列」（现行口径与新准则五类两版利润表通用）：向导新增 `compare_mode` 三档——不比较 / 仅同比（上年同期）/ 同比 + 环比，默认同比 + 环比。同比 = 同一自然期间上移一年（2 月 29 日退化为 2 月 28 日）；环比 = 紧邻的、与本期间等长的上一个期间。报表由 3 列扩为 9 列：项目 / 本期金额 / 上年同期 / 同比增减 / 同比 % / 上期金额 / 环比增减 / 环比 % / 本年累计。
- 增幅口径：`(本期 − 比较期) / |比较期|`，保留两位小数；比较期为 0、或两者相差不足 0.005 时打「—」，既不抛除零也不打印 `-0.00`。合计项在行定义公式算完后同步取三组金额，合计行的同比环比与明细行同口径。
- 版式：利润表改用新增的横向 A4 纸型 `paperformat_cn_landscape` 与报表动作 `action_report_cn_statement_wide`（资产负债表仍走纵向 `paperformat_cn_portrait`）；页眉多打印一行「比较期间：本期 … ；同比 … ；环比 …」。
- 取数改造：`_cn_pl_values()` / `_cn_pl_amounts()` 从「本期 + 本年累计」硬编码改为接受任意 `(date_from, date_to)` 区间；现行口径利润表同步改为区间取数 `_cn_flow_map()`。四组金额各查一次，表尾「未归类损益净额」校验行也带三组对照。
- 实库验证（新建空库 `<your-db>`，期间 2026-10-01~12-31）：2025Q4 收入 100 万 / 成本 60 万、2026Q3 收入 120 万 / 成本 70 万、2026Q4 收入 150 万 / 成本 90 万 → 经营收入本期 1,500,000.00、上年同期 1,000,000.00、同比 +500,000.00（**+50.00%**）、上期 1,200,000.00、环比 +300,000.00（**+25.00%**）、本年累计 2,700,000.00；经营利润 600,000.00 对 400,000.00（+50.00%）、对 500,000.00（+20.00%）。现行口径利润表同期间数字完全一致，新旧两版交叉验证通过。
- 实现注意：比较区间集中在 `_cn_compare_bounds()`，出列统一走 `_cn_fill_compare()`；`compare_mode='yoy'` 时环比三列固定「—」，`'none'` 时整组比较列不渲染（模板按 `data['compare']` 判断）。

## 2026-12-22 · v1.5.1 增值税申报 bug 修复 + 小规模口径（cn_vat_report 20.0.1.1.0）

- 修 bug：勾「包含未记账凭证」时只放宽到草稿，**已取消凭证始终排除**（原实现会连作废发票的税额一起算进申报表）。验证：期间内 1 张已取消发票，勾选前后主表数字完全一致。
- 修 bug：主表第 25 / 27 行原来恒为 0（向导没有入口），现新增「期初未缴税额（多缴为负）」「本期已缴税额」两个字段，第 28 行 `PAYABLE_TOTAL + OPEN_UNPAID - PAID` 才真正可用。
- 修 bug：一行挂多个税种时，销售额按各税种**实际计税依据**分摊（原按税率占比，挂了 0% 免税时免税部分会被吞掉，分摊占比为 0）。算不出计税依据时回落均分。
- 修 bug：一般纳税人的「按适用税率计税销售额」不含 1% 征收率档；5% / 3% / 1% 统一进简易计税；小规模纳税人实现征收率口径——全部销售额进第 5 行、销项税额（第 11 行）为 0、**进项不得抵扣**（第 12 / 17 / 18 行为 0，附表二不取数），应纳税额合计 = 第 21 行。
- 修 bug：金额统一按分四舍五入，并把 `-0.0` 归一为 `0.00`（原来报表「校验」差异列会打印 `-0.00`）。
- 展示：附表一「合计」行的口径说明从行名括号里挪到表下脚注；第 5 行备注改为「5% / 3% / 1% 征收率」。
- 演示数据（`<your-db>` 库，2026-12）：在原有 7 张发票基础上补红字销项 10,000、进项退货 5,000、免税采购 3,000、混档发票（9% 30,000 + 免税 10,000）、小数发票 1,234.57、已取消发票 88,888.88；2026-11 另造小规模 1% 征收率 150,000 与一张进项。
- 实库结果：销项税额 19,660.49、进项税额 6,330.00、应纳税额 13,330.49、简易计税 600.00、应纳税额合计 13,930.49；期初未缴 5,000 + 已缴 3,000 → 期末未缴 15,930.49；两条校验差异 0.00。留抵 20,000 + 转出 1,000 → 应纳 0.00、期末留抵 5,669.51、合计 600.00。小规模 2026-11 → 销售额 150,000、应纳税额 1,500.00、进项 0.00。

## 2026-12-22 · v1.5.0 增值税申报（cn_vat_report，社区版平替）

- 新增 `cn_vat_report` 20.0.1.0.0：企业版增值税申报依赖 `account_reports`（企业版专有），社区版装不上；本模块只用社区版 `account` 的税码（`account.tax`）、税额行（`move.line.tax_line_id`）与已过账凭证自行取数，输出「主表 + 附表一（本期销售情况明细）+ 附表二（本期进项税额明细）+ 校验」，仅依赖 `account`。
- 数据模型：`cn.vat.line`（申报行定义：`code` / `section`(main/a1/a2) / `column_no` 栏次 / `line_type`(data/total/memo) / `formula` / `bucket` 取数档位 / `bold` / `note`）、`cn.vat.tax.map`（税种归类：`tax_id` 级 `scope`(sale/purchase/transfer/simple/exempt) + 档位 + 指定行）。33 行默认定义随模块安装（主表 17 行、附表一 9 行、附表二 7 行），行名、栏次、顺序、公式全部界面可维护。
- 取数口径：销项按 `out_invoice/out_refund/out_receipt` 的带税产品行取 `-balance`，进项按 `in_invoice/in_refund/in_receipt` 取 `balance`；多税种按各税 `amount` 占比分摊销售额；税额取税额行（销售侧取负、采购侧取正）。税率自动分档 13/9/6/5/3/1/0(免税)/其他，5%、3% 销项自动进「简易计税」，免税进 0 档；`cn.vat.tax.map` 里配置的用途优先（转出取绝对值、强制简易、强制免税）。
- 主表链式公式：17 应抵扣合计 = 11 进项 + 13 上期留抵 − 14 进项转出 − 15 免抵退；18 实际抵扣 = min(17, 11)；19 应纳税额 = 11 − 18；20 期末留抵 = 17 − 18；24 应纳税额合计 = 19 + 21 简易；28 期末未缴 = 24 + 25 − 27。
- 报表：QWeb + A4 横向纸型，一页出主表、附表一、附表二和校验表，页脚打印取数口径说明；校验两条——附表一「一般计税档位税额合计」对主表第 11 行、附表二合计对主表第 12 行，附表一合计含简易计税，故校验只取一般计税档位汇总。
- 实库验证（`<your-db>` 库，2026-12）：7 张演示发票（销 13%/9%/6%/3%简易/免税，进 13%/6%）→ 销项 18,100.00、进项 6,980.00、应纳税额 11,120.00、简易 600.00、合计 11,720.00，校验差异 0.00；留抵 20,000.00 场景 → 应纳 0.00、期末留抵 8,880.00、合计 600.00。
- 踩坑记录（Odoo 20 特有）：`ir.model.access` 的 CSV 改为 `id,name,model_id,group_id/id,operation,domain`（`model_id` 填模型名、`operation=crud`），沿用 `perm_read/perm_write` 旧表头报 `ValueError: Invalid field name 'perm_read'`；`ir.actions.report` 已无 `report_file` 字段，写入报 `Invalid field 'report_file'`，且 `qweb-html` 需改 `qweb-pdf`；首次安装失败后 `ir_module_module` 无记录（整体回滚），修好文件直接重跑 `-i` 即可，不必清库。

## 2026-12-22 · v1.4.1 权益法口径修正 + 五类演示数据（l10n_cn_plus 20.0.1.0.5）

- 修口径：v1.4.0 把「其中：对联营企业和合营企业的投资收益」做成按关键字规则匹配的 `item` 行，权益法金额被它独占，导致上层「投资收益」行漏掉权益法部分。改为在科目上打标志——`account.account` 新增 `cn_equity_method`（布尔，科目名含「权益法」也自动认定），`INV_EQ` 行改为 `line_type=memo` + `formula=EQUITY()`，只做披露、不参与科目匹配；向导里权益法金额改按科目集合累计，`EQUITY()` 由公式引擎替换成数值。结果：「投资收益」行完整包含权益法金额，其中项不重复计入类别合计。
- 修归类：`DISC_PL`（终止经营损益）设 `match_priority=20`，避免被「资产处置收益」的关键字「处置」抢走（科目名「终止经营损益-已处置业务」会命中）。
- 兼容：`ir.actions.act_window` 的 `view_mode` 在 Odoo 20 只认 `list`/`list,form`，写 `tree` 前端报 `View types not defined tree found in act_window action 718`（页面「哎呀！出错了」），三个列表动作已全部改掉；「损益科目归类」列表新增「权益法」列。
- 五类演示数据：新增 12 个损益科目（利息收入、权益法投资收益、股利收入、出租收入/成本、资产处置收益、政府补助、营业外支出、资产减值、信用减值、终止经营损益、其他综合收益-外币报表折算差额）+ 13 张 `DEMO-CAS30-*` 凭证（2026-12）。期间 2026-12-01~12-31 出表：经营利润 182,000.00 → 经营及投资利润 318,000.00（投资收益 110,000.00，其中权益法 60,000.00）→ 持续经营利润总额 298,000.00 → **净利润 388,000.00**；终止经营 90,000.00；其他综合收益 7,000.00 → **综合收益总额 395,000.00**；未归类 0.00。
- 独立勾稽：损益类科目原始净额 395,000.00 = 净利润 388,000.00 + 其他综合收益 7,000.00，差异 0.00。
- 踩坑记录：改了模型字段后只跑 `-u` 不跑部署会报 `AttributeError: 'account.account' object has no attribute 'cn_equity_method'`（新字段未建库），要先同步文件再 `-u`；行定义重建后 `account.move.line.cn_pl_line_id` 被外键置空，行级归类需重标；用 `env.ref()` 猜 xmlid 打补丁可能返回 `None` 而静默失效（`DISC_PL` 实际 record id 是 `cn_pl_line_disc`），补丁脚本应改为按 `code` 定位。

## 2026-12-22 · v1.4.0 利润表重构：行定义表 + 分析填列（l10n_cn_plus 20.0.1.0.4）

- 起因：v1.3.1 用「科目编码 → 名称关键字 → 科目类型」三级规则硬编码 24 行，做不出新准则要求的「分析填列」——`6603 财务费用` 要拆成筹资的利息费用、投资的利息收入、经营的汇兑与银行手续费；`6111 投资收益` 中的权益法部分要作为「其中项」再列一次；政府补助、营业外收支、资产处置在新表里统一并入「其他经营类收益」。
- 新增 `cn.pl.line`（利润表项目行定义）：`code` / `name` / `sequence` / `category`(op/inv/fin/tax/disc/oci/total) / `line_type`(明细项·合计项·其中项) / `sign` / `formula` / `balance_mode`(借·贷·净额) / `account_prefixes` / `account_from·to` / `account_keywords` / `match_priority` / `skip_total` / `equity_method` / `bold` / `active`。合计项由小型公式引擎计算（`CAT(op)+CAT(inv)+CAT(fin)`、`T_CONT-CAT(tax)`、`T_NET+T_OCI` 等，支持 `CAT()` 类别合计、`EQUITY()` 权益法金额、项目代码与前向引用），报表结构、行名、顺序、公式全部可在界面维护，不用改代码。
- 行项目严格对齐财政部《一般企业利润表的列报格式和列报方法》，共 44 行：经营 10 行（经营收入 / 经营成本 / 税金及附加 / 销售费用 / 管理费用 / 研发费用 / 经营类信用减值损失 / 经营类资产减值损失 / 资产处置收益 / 其他经营类收益）→ 二、经营利润 → 投资 9 行（投资收益 / 其中：对联营企业和合营企业的投资收益 / 利息收入 / 投资类公允价值变动收益 / 投资类出租收入 / 投资类出租成本 / 投资类信用减值损失 / 投资类资产减值损失 / 其他投资类收益）→ 三、经营及投资利润（即筹资和所得税前利润）→ 筹资 2 行（利息费用 / 其他筹资类费用）→ 四、持续经营利润总额 → 减：所得税费用 → 五、持续经营净利润 → 加：终止经营净利润 → 六、净利润 → 七、其他综合收益的税后净额（不能重分类 4 项 + 将重分类 6 项）→ 八、综合收益总额。营业外收入、营业外支出、其他收益、经营类汇兑、银行手续费不再单列。
- 归类两层：科目级默认归类 `account.account.cn_pl_line_id` + 凭证行级覆盖 `account.move.line.cn_pl_line_id`（优先）。取数四级回落：凭证行 → 科目 → 行定义规则（前缀/关键字/科目区间，按 `match_priority` 排序）→ 旧桶兜底。三个可编辑列表挂在「中国会计 → 设置」：利润表项目行定义 / 损益科目归类 / 凭证明细归类（默认筛「未指定行级归类」的已过账损益行）。
- 其中项（`line_type=memo`、`skip_total=True`）不重复计入类别合计；如「其中：对联营企业和合营企业的投资收益」与「经营利润及以权益法核算的投资产生的收益」。
- 报表页眉「编制口径」打印准则依据、分档执行时间与「行定义 N 行；未归类科目 M 个」；表尾固定「校验：未归类损益净额（应为 0.00）」自检行。
- 实库验证（`<your-db>` 库，2026-12-01~12-22）：经营收入 1,200,000.00、经营成本 720,000.00、销售费用 60,000.00、管理费用 175,000.00、研发费用 80,000.00、其他经营类收益 −5,000.00 → 经营利润 160,000.00；筹资 −15,000.00（利息费用 12,000.00 + 其他筹资类费用 3,000.00）→ 持续经营利润总额 145,000.00 → 净利润 145,000.00 → 综合收益总额 145,000.00；本年累计净利润 −803,597.22；未归类 0.00；与损益类科目原始借贷净额独立勾稽一致。
- 行级覆盖演示：同一张凭证（`MISC/2026/12/0009`）中 3,000.00 手续费手工归「其他筹资类费用」，同科目另一笔 2,000.00 按规则归「其他经营类收益」。
- 踩坑记录：Odoo 20 视图只能用 `<list>`（写 `<tree>` 报 `Invalid view type`）；搜索视图 `<group>` 不支持 `expand`（RELAXNG 校验失败）；`_sql_constraints` 已废弃，改用 `models.Constraint('UNIQUE(code)', ...)`；数据文件为 `noupdate="1"`，重排行集必须先删 `cn.pl.line` 记录与对应 `ir.model.data` 再升级，`-u` 才会重建。

## 2026-12-22 · v1.3.1 新列报准则五类利润表（l10n_cn_plus 20.0.1.0.2）

- `l10n_cn_plus` 报表向导新增「利润表（新准则五类·30号）」：按《企业会计准则第30号——财务报表列报》（财会〔2026〕11号）把损益分为经营 / 投资 / 筹资 / 所得税费用 / 终止经营五类，列示「经营利润」「经营及投资利润（即筹资和所得税前利润）」「持续经营利润总额」「持续经营净利润」「净利润」「综合收益总额」六个合计项；现行口径利润表保留不变，两版并存。
- 科目归类：4 位准则科目编码 → 科目名称关键字（兼容 Odoo 官方 6 位编码科目表）→ 科目类型兜底；财务费用按名称区分汇兑（经营）与利息费用（筹资）。
- 报表模板：标题动态化，新口径页眉多打印一行「编制口径」与准则文号；合计行统一加粗，现行口径报表同步受益。
- 实库验证（`<your-db>` 库）：手工造 8 张演示凭证（收入 120 万、成本 72 万、销售费用 6 万、工资 15 万、研发 8 万、设备采购 2.5 万、银行利息 1.2 万、汇兑损失 0.3 万），新口径本期净利润 150,000.00，与旧口径、与损益类科目借贷净额三方一致；累计 -798,597.22（含 12 月前 948,597.22 折旧）。

## 2026-12-22 · v1.3.0 固定资产模块（account_asset 社区平替）

- 新增 `account_asset` 20.0.1.0.0：企业版 `account_asset` 的开源平替，模块技术名保持一致，`filing_management_asset` 可直接安装，无需企业版授权。
- 数据模型：`account.asset`（卡片，chatter + 活动，状态 `draft/open/paused/close`）、`account.asset.line`（折旧明细，`draft` 待计提 / `review` 凭证待审核 / `posted` 已计提）、`account.asset.category`（类别默认折旧政策与科目）；`account.move` 增加 `asset_id`、`asset_line_id` 反查。
- 折旧：直线法与双倍余额递减法；按月 / 季 / 年计提；计划按「入账日 + N 期取期末」，末期吸收尾差；凭证 `move_type=entry`，借 `660200 折旧费用` / 贷 `151100 累计折旧`。
- 中国凭证审核衔接：命中 `l10n_cn_plus` 的 `cn_require_voucher_review` 时，折旧先建草稿凭证并把折旧行置「凭证待审核」，他人审核记账后通过「同步凭证状态」或 `action_sync_state()` 转「已计提」；新增每日定时任务「固定资产：自动计提到期折旧」（先同步、再计提到期行）。
- 安装初始化 `post_init_hook`：补齐科目 `151100` / `660200`，建默认类别「MACH 机器设备」，无资产时创建 3 张示例资产。
- 新增文档 `docs/account_asset-实施说明.md`（折旧口径、审核链路、演示数据、Odoo 20 定制库踩坑），补全模块 README；仓库 README 模块清单、安装顺序、目录结构与已验证范围同步更新。

## 2026-12-13 · v1.2.0 豆包模块加强 + 工作模式图标

- `doubao_ai_manager` 20.0.1.1.0：新增 `doubao.ai.log` 调用日志（用途/模型/耗时/HTTP/重试次数/tokens/错误原文），列表整行标红、图表与透视表按用途看调用量与耗时，每日定时按保留天数清理。
- 新增失败重试（网络错误与 408/409/425/429/5xx，退避 1s/2s/3s 封顶）与熔断（窗口内真实失败达阈值即停外呼），熔断只统计 `http_status>0` 的失败，避免「没配 Key」误伤。
- 新增 `doubao.prompt.template` 提示词模板（内置 `cs_reply`、`reconcile_summary`），改口径不用改代码；模板缺失或被停用时回落代码内置文案。
- 工单新增 `confidence_level` 置信档（高/中/低，与 auto 模式同阈值）、`age_hours`、`is_stale` 超时未回复（可筛选、列表标红），以及「批量重算草稿」「存为知识库」「标记待人工」。
- 新增菜单「配置 → 提示词模板」「运行监控 → AI 调用日志」；AI 设置页补重试/熔断/SLA/日志保留天数与实时熔断状态，测试连接改为回显模型、耗时、HTTP 码与错误原因。
- 模块图标换为「豆包工作模式」公文包标识（512×512 圆角透明底）。
- 文档：技术文档新增第 10 章（调用链、重试与熔断、模板解析、工单侧能力、权限与定时任务、升级自检、边界）；使用指南 4.5 补参数表与 6 条排障项；用户指南第 7 节改为图文版（置信档、提示词模板、调用日志、AI 设置共 6 张截图）。

## 2026-12-13 · v1.1.0 扫码枪自动适配

- `mes_pipeline` 20.0.1.1.0：新增 `mes.scanner.profile`（条码清洗 / 自动提交 / 静默判定 / 防连击 / 按人分配），自带两条默认配置。
- 扫码框改为 OWL 字段组件 `mes_scanner`：焦点常驻、Enter 或静默判定自动提交、提交后不重开弹窗、声光反馈、`api_scan` 只刷新字段。
- 新增 `api_scan` 服务端入口（不抛异常，返回扁平结果字典），按钮 `action_scan` 复用同一逻辑。
- 自动匹配工序：按岗位范围内顺序最靠前的待过工序定位；错误提示区分「没找到订单 / 工序不归本岗位 / 岗位没绑工序」。
- 修复：安全 XML 不再在组上写 `user_ids`（升级会把操作工踢出组，扫码台报 Access Error）；组补 `implied_ids` 内含 `User`。
- 修复：`record.update` 逐字段写回，只读字段写失败时不再导致扫码框卡住。
- 文档：技术文档补 2.4.1 扫码枪实现要点、Owl 3 与权限组三条 Odoo 20 踩坑；使用指南补 4.4.1 扫码枪配置；用户指南第 6 节改为扫码枪实拍图文。

## 2026-12-13 · v1.0.0 开源首发

- 新增 `website_cn_icp` 20.0.1.0.0：网站页脚 ICP/公安备案号、网站配置内维护入口、备案台账关联。
- 新增文档：`docs/技术文档.md`、`docs/使用指南.md`、`docs/用户指南.md`，补齐 `filing_management_contract/project/asset`、`website_cn_icp` 的模块 README。
- 统一仓库许可证为 LGPL-3（`__manifest__.py` 的 `license` 同步为 `LGPL-3`）。

## 历史版本（开库前）

| 模块 | 版本 | 要点 |
|---|---|---|
| cn_payment_collection | 20.0.1.5.0 | 静态码收款、支付宝/微信回调、自动记账、账单导入对账 |
| cn_payment_collection | 20.0.1.3.1 | 名称与收款方式字段迁移脚本（`migrations/20.0.1.3.1`） |
| l10n_cn_plus | 20.0.1.0.1 | 中国式凭证三签、中文账簿、资产负债表/利润表、期末结转 |
| filing_management | 20.0.1.0.0 | 备案台账、两级审批、到期预警、备案登记表 PDF |
| mes_pipeline | 20.0.1.0.0 | 27 道工序扫码防错、工艺指南按岗位上发与阅读确认 |
| doubao_ai_manager | 20.0.1.0.0 | 四类自动对账、客户来信 AI 客服、知识库 |
| filing_management_contract/project/asset | 20.0.1.0.0 | 备案与订单、项目、资产的关联页签 |
