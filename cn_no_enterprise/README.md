# cn_no_enterprise — 社区版收敛：屏蔽企业版设置入口 + 自研替代

## 这个模块解决什么问题

社区版 Odoo 没有 `quality_control`、`stock_barcode`、`mrp_mps`、`product_barcodelookup` 这些企业版模块的源码，但社区版 `stock` / `mrp` 的设置视图里**仍然保留着这些开关**，用 `widget="upgrade_boolean"` 渲染成「企业」徽标：

- 库存 → 作业：质量 `quality_control`
- 库存 → 条码：条码扫描器 `process_operations_barcodes`、库存条形码数据库 `process_stock_barcodelookup`
- 制造 → 作业：工单扫码 `process_mrp_barcodes`、质量 `quality_control_mrp`
- 制造 → 计划：主生产计划 `mrp_mps`

这些开关在社区版里**勾了也装不上**，只会弹“升级企业版”。留着它们有三个实际坏处：客户误以为系统依赖企业版、实施时被反复追问“为什么点了没用”、以及有人真去装企业版把自研模块顶掉（同名 `account_asset` 冲突、视图锚点丢失）。

## 做了什么

**1. 屏蔽**（`views/res_config_settings_views.xml`，两条继承）

| 页面 | 被移除的节点 |
| --- | --- |
| 库存设置 | `setting[@id='quality_control']`、`block[@name='barcode_setting_container']`（整块，含两项条码，避免留空标题） |
| 制造设置 | `setting[@id='process_mrp_barcodes']`、`setting[@id='quality_control_mrp']`、`block[setting[@id='mrp_mps']]`（只有 MPS 的「计划」区块整块移除） |

**2. 顶替**（在移除位置插入「替代方案（社区版自带）」区块，直接给到自研模块入口）

| 原企业版功能 | 本项目替代 | 入口按钮 |
| --- | --- | --- |
| 条码扫描器 / 工单扫码 | `mes_pipeline` 扫码台 | 打开扫码台、扫码枪配置 / 扫描记录 |
| 质量检查 | `mes_pipeline` 首件确认 + `cn_warehouse_qc` | 首件确认、不良品转库、盘点计划 |
| 主生产计划 MPS | `mes_shift_planning` | 工序排产、排班计划 |

## 依赖与边界

- `depends`：`stock`、`mrp`、`mes_pipeline`、`cn_warehouse_qc`、`mes_shift_planning`；**不含任何企业版模块**。
- 只改设置页面的视图，不动数据模型、不动业务流程；卸载模块即恢复 Odoo 原样。
- 会计类企业版入口（`account_avatax`、`account_intrastat`、`account_sepa_direct_debit`、`account_iso20022`、`account_extract`、`account_3way_match`、`account_batch_payment`、`currency_rate_live`、`account_budget`）与销售类（`sale_commission`、`sale_amazon`、`sale_shopee`）本模块**未处理**，需要时按同样方式追加。

## 安装与验收

```bash
sudo systemctl stop odoo20
sudo -u odoo /opt/odoo20/venv/bin/python3 /opt/odoo20/server/odoo-bin \
  -c /opt/odoo20/config/odoo.conf -d <db> -i cn_no_enterprise --stop-after-init
sudo systemctl start odoo20
```

> 若之前用其他模块（如 cn_warehouse 20.0.1.0.1）移除过同一批节点，必须先升级那个模块把旧视图删掉再装本模块，否则会报 `Element '<xpath expr="//setting[@id=..]">' cannot be located in parent view`（继承是顺序叠加的，前一个视图删掉的节点后一个视图找不到）。

验收（实库 Odoo 20，2026-12-30）：8 项断言全 PASS——库存质量/条码区块、制造工单扫码/质量/MPS 均已不在合并视图里；两个「替代方案」区块已插入且按钮解析到真实动作（扫码台 645、扫码枪配置 647、首件确认 729、不良品转库 743、盘点计划 741 等）；`-i` 升级日志 0 ERROR，服务 active。

## 踩坑记录

- `//block[@title='Planning']` 不行：Odoo 明令「View inheritance may not use attribute 'title' as a selector」（可翻译属性不能做选择器）。改用相对谓词 `//block[setting[@id='mrp_mps']]`。
- 同一节点被两个自研模块先后 `position="replace"` 会失败，必须把移除集中到一个模块里（本模块就是那个唯一模块），其他模块不要再重复移除。
