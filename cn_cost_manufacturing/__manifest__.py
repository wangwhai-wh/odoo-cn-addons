# -*- coding: utf-8 -*-
{
    "name": "制造成本归集分摊 (cn_cost_manufacturing)",
    "version": "20.0.1.0.0",
    "author": "Custom (cn_cost_manufacturing)",
    "category": "Accounting/Localizations",
    "summary": "按工单归集直接材料/直接人工/制造费用，工时分摊间接费用，联副产品按售价比例分摊，完工入库结转实际成本",
    "description": """
制造成本归集分摊（cn_cost_manufacturing）
============================================

面向生产制造场景，在标准 mrp/stock_account 计价之上补一套中国习惯的成本核算链路：

* **成本归集单**：按生产工单归集直接材料、直接人工、制造费用；
* **费用分摊**：制造费用按工单工时占比分摊（无工时数据时回落材料成本占比）；
* **联副产品**：同一工单多产出时，联合成本按各产品预计售价（售价 × 数量）比例分摊；
* **完工结转**：生成「制造费用分摊」「完工入库结转」成本凭证，接入业务单据-凭证核对；
* 口径：实际成本法；在制品期末简化不结转（料工费挂生产成本借方，完工入库才转库存商品）。

科目映射（企业准则 cn_large_bis）
--------------------------------
* 领料投产：借 5001 生产成本 / 贷 1403 原材料；
* 间接费用归集：借 5101 制造费用 / 贷 应付职工薪酬、累计折旧、银行存款；
* 费用分摊结转：借 5001 生产成本 / 贷 5101 制造费用（期末分摊后清零）；
* 完工入库：借 1405 库存商品 / 贷 5001 生产成本。
    """,
    "depends": ["account", "stock", "stock_account", "mrp", "mrp_account"],
    "data": [
        "data/sequence.xml",
        "security/ir.access.csv",
        "views/cn_cost_order_views.xml",
    ],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
