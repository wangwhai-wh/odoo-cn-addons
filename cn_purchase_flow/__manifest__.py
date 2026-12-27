# -*- coding: utf-8 -*-
{
    "name": "采购协同 (cn_purchase_flow)",
    "version": "20.0.1.0.1",
    "author": "Custom (cn_purchase_flow)",
    "category": "Accounting/Localizations",
    "summary": "请购申请与审批、供应商内控（冻结/信用额度警告或阻止）、预付款凭证链路，审批后转采购订单",
    "description": """
采购协同（cn_purchase_flow）
================================

在标准 purchase 之上补一层中国习惯的采购协同流程：

* **请购单**：部门/申请人/建议供应商/协议编号/明细行，提交审批、驳回；
* **转采购订单**：审批通过后按请购行生成标准采购订单并回链；
* **供应商内控**：冻结供应商禁止转单；信用额度按策略警告或阻止；
* **预付款凭证**：采购订单预付生成预付账款凭证，兼容中国凭证审核态。

科目映射（企业准则 cn_large_bis）
--------------------------------
* 预付款：借 1123 预付账款 / 贷 银行存款；
* 到票结算：原生采购账单确认后冲抵预付（原生流程，本模块回链预付凭证）。

边界：询价比价、补货规则自动触发采购申请、采购协议合同单据、入库暂估凭证
属后续采购/MRP 链路，本模块不重复实现。
    """,
    "depends": ["purchase", "account", "l10n_cn_plus"],
    "data": [
        "data/sequence.xml",
        "security/ir.access.csv",
        "views/cn_purchase_request_views.xml",
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
