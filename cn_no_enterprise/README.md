# cn_no_enterprise — 社区版收敛：屏蔽企业版设置入口 + 自研替代

## 这个模块解决什么问题

社区版 Odoo 没有企业版应用的源码，但社区版设置视图里**仍然保留着这些开关**，用 `widget="upgrade_boolean"` 渲染成「企业」徽标；勾上去只会弹“升级企业版”。留着有三个实际坏处：客户误以为系统依赖企业版、实施时被反复追问“为什么点了没用”、有人真去装企业版把自研模块顶掉（同名 `account_asset` 冲突、视图锚点丢失、27 道工序扫码被抢作业类型）。

## 1. 屏蔽清单（16 个开关 + 2 个整块 + QIF）

| 设置页 | 被隐藏的节点 | 对应企业版应用 |
| --- | --- | --- |
| 库存 | `quality_control`、「条码」整块 `barcode_setting_container`（条码扫描器 + 库存条形码数据库） | `quality_control`、`stock_barcode`、`stock_barcode_barcodelookup` |
| 制造 | `process_mrp_barcodes`、`quality_control_mrp`、「计划」整块（只有 MPS） | `stock_barcode`、`quality_control`、`mrp_mps` |
| 会计 | `avatax_settings`、`update_exchange_rates`、`intrastat_statistics`、`account_batch_payment`、`collect_customer_payment`、`sepa_payments`、`account_ocr_settings`、`account_budget`、QIF Import | `account_avatax`、`currency_rate_live`、`account_intrastat`、`account_batch_payment`、`account_sepa_direct_debit`、`account_iso20022`、`account_extract`、`account_budget`、`account_bank_statement_import_qif` |
| 采购 | `three_way_matching` | `account_3way_match` |
| 产品 | `process_barcode_lookup_setting` | `product_barcodelookup` |
| 销售 | `setting_commission`、`amazon_connector`、`shopee_connector` | `sale_commission`、`sale_amazon`、`sale_shopee` |

**实现方式：一律用 `position="attributes"` 加 `invisible="1"`，不删节点。** 删节点（`position="replace"`）会让其它模块锚定同一节点的 xpath 报 `cannot be located in parent view`，上一版就踩过；隐藏属性既保留节点又不动别人的继承链，卸载模块即恢复原样。

## 2. 替代清单（4 个「替代方案（社区版自带）」区块）

| 原企业版功能 | 本项目替代 | 入口按钮（实库动作 ID） |
| --- | --- | --- |
| 条码扫描器 / 工单扫码 | `mes_pipeline` 扫码台 | 打开扫码台 645、扫码枪配置 647、扫描记录 |
| 质量检查 | `mes_pipeline` 首件确认 + `cn_warehouse_qc` | 首件确认 729、不良品转库 743、盘点计划 741 |
| 主生产计划 MPS | `mes_shift_planning` | 工序排产、排班计划 |
| 会计报表引擎 / 增值税 / 对账 | `cn_vat_report`、`l10n_cn_plus`、`cn_account_reconcile`、`cn_payment_collection` | 增值税申报、利润表（新准则五类）、资产负债表、业务单据-凭证核对、收款对账单 |
| 三单匹配 | `cn_purchase_flow` + `cn_account_reconcile` | 采购请购单、业务单据-凭证核对 |

## 3. 依赖与边界

- `depends`：`stock`、`mrp`、`account`、`purchase`、`product`、`sale` + 自研 `mes_pipeline`、`cn_warehouse_qc`、`mes_shift_planning`、`cn_vat_report`、`l10n_cn_plus`、`cn_account_reconcile`、`cn_payment_collection`、`cn_purchase_flow`；**不含任何企业版模块**。
- 只改设置页视图，不动模型与业务流程；卸载即恢复。
- 留下的属于社区版正常功能（如「包装」「批次/波次」「运输管理」等），未做处理。

## 4. 安装

```bash
sudo systemctl stop odoo20
sudo -u odoo /opt/odoo20/venv/bin/python3 /opt/odoo20/server/odoo-bin \
  -c /opt/odoo20/config/odoo.conf -d <db> -i cn_no_enterprise --stop-after-init
sudo systemctl start odoo20
```

> 若之前用别的模块 `replace` 删过同一批节点，必须先升级那个模块把旧视图删掉再装本模块。

## 5. 验收（实库 Odoo 20，2026-12-30，20.0.1.0.1）

- 16 个 setting + QIF 导入 + 2 个整块：**全部 PASS**（均在合并后的 `res.config.settings` 视图里带上 `invisible="1"`）。
- 4 个「替代方案」区块已插入，7 个替代 setting 全部存在且按钮解析为真实动作 ID。
- 全站扫描“仍可见的企业版 `upgrade_boolean` 开关”：**0 个**。
- `-u cn_no_enterprise` 升级日志 0 ERROR，服务 active。

## 6. 踩坑记录

- `//block[@title='Planning']` 不行：Odoo 明令「View inheritance may not use attribute 'title' as a selector」（可翻译属性不能做选择器），改用相对谓词 `//block[setting[@id='mrp_mps']]`。
- 两个自研模块先后 `replace` 同一节点会失败；现在统一改成 `invisible` 属性，彻底绕开这个坑。
- QIF 导入那条没有 `id`，得用 `//setting[field[@name='module_account_bank_statement_import_qif']]` 选。
