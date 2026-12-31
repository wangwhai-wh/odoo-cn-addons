# 第二轮细节 Bug 审计与修复对照（odoo20-cn-addons，24 模块）

**结论**：第二轮按"源码抽事实 → 实机 registry 逐条核对"的方式，对 24 个模块做了四层扫描，共修 **8 处代码缺陷 + 11 个模块的描述元数据缺陷**，全部已上线（`odoo20.service` active、升级 0 ERROR）。结构性错误（引用、视图字段、域名、按钮、菜单、compute 依赖、cron、报表模板）复检后**全部为 0**。

---

## 一、审计方法：让 registry 当唯一裁判

上一轮靠读日志找问题，覆盖不全。这一轮改成把源码抽成结构化事实，再拿实机 `registry` 逐条核对——不存在的字段、模型、方法，registry 一定认得出来，蒙不过去。

| 层 | 做什么 | 规模 |
|---|---|---|
| 事实抽取 | AST + ElementTree 解析全部 py/xml，产出模块、记录、视图、菜单、引用、字段、depends 事实包 | 24 模块 / 191 py / 121 xml / 531 记录 / 224 视图 / 125 菜单 / 1547 字段声明 |
| 引用层校验 | 逐条比对 xmlid、视图字段、按钮方法、菜单 action、env 模型、comodel、_order、domain、group_by | 13 项指标 |
| 表达式层校验 | 校验 `decoration-*`/`invisible`/`readonly`/`required` 里的字段与 selection 值 | 4489 条表达式 |
| compute 依赖 | 提取每个 compute 方法体访问的 `self.xxx`，与 `@api.depends` 比对 | 167 个 compute 字段 |
| 静默失效 | cron 指向的方法、报表动作的模板、邮件模板的模型 | 38 cron + 全部报表/模板 |
| 语义启发式 | 时区、除零、精度、吞异常、sudo、eval、裸 SQL | 逐条人工核实 |

### 复检结果（修复后重跑）

| 指标 | 首轮（口径未修正） | 修正口径后 | 本轮修复后 |
|---|---|---|---|
| xmlid_missing | 4 | 0 | 0 |
| view_field_missing | 9 | 0 | 0 |
| action_ref_missing | 17 | 0 | 0 |
| groupby_field_missing | 6 | 0 | 0 |
| env_model_missing | 265 | 0 | 0 |
| domain_field_missing | 82 | 0 | 0 |
| button/order/comodel/menu/view_parse | — | 0 | 0 |
| expr_field_missing | 269 | 4（`.length` 误报） | 4 |
| selection_value_invalid | — | 18（`'all'` 冗余） | 18 |
| missing_depends | 154（变量口径误报） | 0 | 0 |
| cron_bad / report_bad / template_bad | — | 0 | 0 |
| manifest RST 警告 | 10 | — | **0** |

> 首轮那批几百条，绝大多数是我自己的解析口径错误，不是代码错。三个典型口径坑已记入方法：继承视图必须用 `get_combined_arch()`（Odoo 20 返回 str 而非 Element）；属性表达式作用于视图自身的模型，只有 `domain` 作用于字段的 comodel；`%(module.xmlid)d` 在 arch 里已被解析成数字 id。

---

## 二、修复项对照（8 项代码缺陷）

### D01 支付宝请求时间戳用了服务器 UTC 时间

| | 内容 |
|---|---|
| 位置 | `cn_payment_collection/services/alipay.py:41` |
| 现象 | 调用 `alipay.trade.precreate` 时 `timestamp` 比北京时间早 8 小时 |
| 根因 | 服务器时区是 `Etc/UTC`；支付宝要求 `timestamp` 为北京时间，偏差过大会以时间戳非法拒单 |
| 修复 | 新增 `CN_TZ = timezone(timedelta(hours=8))` 与 `cn_now()`，改用 `cn_now().strftime(...)` |

修复前 → 修复后（同一时刻实测）：

```
datetime.now()        → 2026-12-31 08:24:47   ← 发给支付宝的 timestamp（错）
cn_now()              → 2026-12-31 16:24:47   ← 修复后
差值                   → 8.0 小时
```

### D02 周期盘点自动开单取了 UTC 日期

| | 内容 |
|---|---|
| 位置 | `cn_warehouse_qc/models/cn_count_plan.py:229` |
| 现象 | 北京时间 00:00–08:00 之间，cron 仍把"今天"算成前一天 |
| 根因 | `date.today()` 取的是系统（UTC）日期；`_cron_generate_due_plans` 用它算月度/季度/半年区间，跨日窗口会开错期或漏开 |
| 修复 | 改用 `datetime.now(CN_TZ).date()`，显式按中国自然日 |

跨日实测（同一瞬间，北京 2027-01-01 00:30 = UTC 2026-12-31 16:30）：

```
修复前 date.today()            → 2026-12-31   ← 新年第一天开单会落进上一年度
修复后 datetime.now(CN).date()  → 2027-01-01
```

### D03 期末结转向导默认日期不跟用户时区

| | 内容 |
|---|---|
| 位置 | `l10n_cn_plus/wizard/cn_period_close.py:16-17` |
| 现象 | 月初 00:00–08:00 打开向导，开始日期会落在上个月 1 日 |
| 根因 | `fields.Date.today()` 是 UTC 今天，不是用户时区今天 |
| 修复 | 改为 `fields.Date.context_today(self)` |

实测（admin，时区 Asia/Shanghai）：开始日期 `2026-12-01`、结束日期 `2026-12-31` ✔

### D04 报表向导默认年度区间同样偏差

| | 内容 |
|---|---|
| 位置 | `l10n_cn_plus/wizard/cn_report_wizard.py:129-130` |
| 现象 | 年初 00:00–08:00 打开报表向导，"开始日期"会落进上一年 1 月 1 日 |
| 修复 | `context_today(self).replace(month=1, day=1)`，结束日期同样 `context_today(self)` |

实测：`2026-01-01 ~ 2026-12-31` ✔

### D05 单据核对表日期列按 UTC 截断

| | 内容 |
|---|---|
| 位置 | `cn_account_reconcile/wizard/cn_reconcile_wizard.py:92、135` |
| 现象 | 出库/收款发生在北京时间凌晨，核对表显示的日期比实际早一天，与凭证日期对不上 |
| 根因 | `fields.Datetime.now().strftime('%Y-%m-%d')` 直接截 UTC 时间 |
| 修复 | 改为 `fields.Datetime.context_timestamp(self, ...).date().isoformat()`，按用户时区取日期 |

### D06 MES 生产拣货单自动校验失败被静默吞掉

| | 内容 |
|---|---|
| 位置 | `mes_pipeline/models/mes_order.py:210-213` |
| 现象 | 开工时若 `button_validate()` 失败（缺批次、库位不允许等），异常被 `except Exception: pass` 吃掉；拣货单停在"待处理"，但订单已回填 `production_picking_id`，界面看起来已发料，**库存实际没扣** |
| 影响 | 账实不符，且事后无任何痕迹可查 |
| 修复 | 保留"不阻断开工"的原有行为，但改为 `_logger.warning(...)` + `order.message_post(...)` 写明"可能仍为待处理、库存未扣减、请仓库人工确认" |

### D07 MES 成品检验单创建失败被静默吞掉

| | 内容 |
|---|---|
| 位置 | `mes_pipeline/models/mes_order.py:242-243` |
| 现象 | 完工时 `quality.inspection` 建单失败（字段变更、模板异常）无任何记录，QMS 侧凭空少一张单 |
| 修复 | 改为 `_logger.warning('MES %s 生成成品检验单失败：%s', ...)` |

### D08 增值税申报表税额分摊失败无痕迹

| | 内容 |
|---|---|
| 位置 | `cn_vat_report/wizard/cn_vat_report_wizard.py:134` |
| 现象 | 一行挂多个税种时，`compute_all` 失败就静默退回"均分"；申报表按均分算出的税额没有任何日志可解释 |
| 修复 | 留 `_logger.warning(...)`，记录行 id 与税 id，业务行为（退回均分）不变 |

---

## 三、修复项对照（11 个模块的描述元数据）

`description` 会被 Odoo 应用商店与"应用详情"页当 RST 渲染。中文按 2 列宽计算，下划线比标题短一列就报警；`**强调**` 跨行或未闭合会把裸星号直接印在页面上。本轮把 24 个模块全量过了一遍（含单引号写法的 manifest），清掉内联标记并按显示宽度重算下划线。

| 模块 | 修复前 | 修复后 |
|---|---|---|
| cn_purchase_flow | 1 条 RST 警告（标题下划线短） | 0 |
| cn_warehouse_qc | 4 条（`**`/反引号未闭合 ×20 处） | 0 |
| mes_pipeline | 2 条（`**` ×20 处） | 0 |
| cn_no_enterprise | 2 条（反引号 ×58 处） | 0 |
| account_asset | 1 条 | 0 |
| cn_account_reconcile | 1 条（标题下划线短） | 0 |
| cn_cost_manufacturing | 1 条 | 0 |
| cn_payment_collection | 1 条（标题下划线短） | 0 |
| cn_vat_report | 1 条 | 0 |
| cn_warehouse | 1 条 | 0 |
| mes_shift_planning | 1 条 | 0 |
| cn_website_seo | 1 条（单引号 manifest，标题宽 43 > 下划线 42） | 0 |

汇总验证：升级日志 `WARNING/2` 计数 **10 → 0**，全模块 docutils 渲染 `modules_with_rst_warnings 0`。

---

## 四、看起来像 Bug、实际不是（已逐条核实，避免误修）

| 候选 | 核实结论 |
|---|---|
| `duplicated_ref_ids.length` 等 4 条表达式"字段不存在" | Odoo 表达式里的记录集 `.length` 属性，原生写法，非字段 |
| 18 条 `type_tax_use in ('sale','all')` | 来自原生 settings 视图，`'all'` 是多余值但 `in` 仍能匹配 `sale`，不影响筛选 |
| 10 个 compute 字段没有 `@api.depends` | 都是 `fields.Integer(compute=...)` 非存储字段，读取时实时计算、不进缓存，缺 depends 无害 |
| 28 处除法 | 全部有外层保护（`if order.amount_untaxed else 0.0`、`if total_value <= 0: raise`、`if rec.planned_hours` 等），无除零路径 |
| `eval(text, {'__builtins__': {}}, {})`（利润表合计公式） | 已先按 `[A-Za-z_]\w*` 把标识符替换成数字字面量（未知代码直接 `KeyError`），再用 `^[-+*/().0-9\s]+$` 白名单校验字符集，且公式来自本模块硬编码模板、非用户输入；保留 |
| 80 处 `sudo()` | 均为系统自动生成的凭证/通知等内部写入，未对外暴露按钮 |
| 5 处 `except Exception` 中另外 2 处 | 属"模块可选"保护（`if 'x.y' not in self.env: return`），合理 |

---

## 五、保留项与已知限制（非本轮缺陷）

- **服务器时区仍为 UTC**：不改系统时区（会影响已入库的时间数据解释），改在代码层显式使用中国时区/用户时区，这是 Odoo 的标准做法。
- 资产负债表差约 414 万：期初余额未初始化，属数据准备问题。
- 公司本位币为 USD，界面金额显示 `$`：公司设置项，非代码缺陷。
- 自签证书 `CN=odoo20` 无 IP SAN、`base_url` 仍指向旧地址：部署配置项。
- 27 张历史"已过账未审核"凭证（26 张造数 + 1 张 `WH/OUT/00006`）：上一轮遗留，是否批量标记为系统自动生成待你决定。

---

## 六、变更清单

| 模块 | 版本 | 变更 |
|---|---|---|
| cn_payment_collection | 20.0.1.5.3 | D01 + 描述 RST |
| cn_warehouse_qc | 20.0.1.0.1 | D02 + 描述 RST |
| l10n_cn_plus | 20.0.1.1.2 | D03、D04 |
| cn_account_reconcile | 20.0.1.1.2 | D05 + 描述 RST |
| mes_pipeline | 20.0.3.1.1 | D06、D07 + 描述 RST |
| cn_vat_report | 20.0.1.1.2 | D08 + 描述 RST |
| cn_purchase_flow / cn_no_enterprise / account_asset / cn_cost_manufacturing / cn_warehouse / mes_shift_planning / cn_website_seo | 各 +1 | 描述 RST |

部署方式：文件落到 `/opt/odoo20/addons/odoo20-cn-addons/`，按模块 `-u` 升级，服务重启。三次升级 `ERROR` 均为 0，服务状态 `active`。

审计脚本与原始结果留在 `第二轮审计脚本\` 目录，可原样复跑：`audit2.py`（事实抽取）、`audit2_v.py`（引用层）、`audit5_expr.py`（表达式层）、`audit6_depends.py` + `audit6_v.py`（compute 依赖）、`audit7_jobs.py`（cron/报表/模板）、`verify_r2.py`（时区修复验证）、`check_rst_local.py`（描述自检）。
