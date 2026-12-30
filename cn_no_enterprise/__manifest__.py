# -*- coding: utf-8 -*-
{
    "name": "社区版收敛：屏蔽企业版设置入口 + 自研替代 (cn_no_enterprise)",
    "version": "20.0.1.0.1",
    "category": "Hidden/Tools",
    "author": "Custom (cn_no_enterprise)",
    "summary": "把库存/制造/会计/采购/产品/销售设置里只对企业版有意义的入口屏蔽掉，换成自研模块的扫码、质检、排产、税务报表与单据核对入口",
    "description": """
社区版收敛：屏蔽企业版设置入口 + 自研替代
=========================================

社区版没有这些企业版应用的源码，但社区版设置视图里仍然保留着开关，用 `widget="upgrade_boolean"`
渲染成「企业」徽标；点上去只会得到“升级企业版”的提示，容易误以为系统依赖企业版。

本模块做两件事：

1. **屏蔽**（用 `invisible` 属性隐藏，不删节点——删节点会让其它模块锚定同一节点的 xpath 报错）：

* 库存：质量 `quality_control`、整块条码 `barcode_setting_container`（条码扫描器 / 库存条形码数据库）
* 制造：工单扫码 `process_mrp_barcodes`、质量 `quality_control_mrp`、MPS 区块
* 会计：AvaTax `avatax_settings`、汇率自动更新 `update_exchange_rates`、Intrastat `intrastat_statistics`、
  批量付款 `account_batch_payment`、SEPA 代扣 `collect_customer_payment`、SEPA/ISO20022 `sepa_payments`、
  发票 OCR `account_ocr_settings`、预算 `account_budget`、QIF 导入
* 采购：三单匹配 `three_way_matching`
* 产品：条码数据库 `process_barcode_lookup_setting`
* 销售：销售佣金 `setting_commission`、Amazon `amazon_connector`、Shopee `shopee_connector`

2. **顶替**：在原位置插入「替代方案（社区版自带）」区块，直接给到自研模块入口：

* 扫码作业 / 工单扫码 → `mes_pipeline` 扫码台、扫码枪配置、扫描记录
* 质量检验 → `mes_pipeline` 首件确认 + `cn_warehouse_qc` 不良品转库、盘点计划
* 生产计划（MPS）→ `mes_shift_planning` 工序排产、排班计划
* 中国税务与报表 → `cn_vat_report` 增值税申报、`l10n_cn_plus` 利润表（新准则）、资产负债表
* 单据与凭证核对 → `cn_account_reconcile`、`cn_payment_collection` 收款对账单
* 采购内控（三单匹配）→ `cn_purchase_flow` 采购请购单

不引入、也不依赖任何企业版模块：`depends` 只有社区模块与自研模块。
""",
    "depends": [
        "stock", "mrp", "account", "purchase", "product", "sale",
        "mes_pipeline", "cn_warehouse_qc", "mes_shift_planning",
        "cn_vat_report", "l10n_cn_plus", "cn_account_reconcile", "cn_payment_collection", "cn_purchase_flow",
    ],
    "data": ["views/res_config_settings_views.xml"],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
