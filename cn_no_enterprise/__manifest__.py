# -*- coding: utf-8 -*-
{
    "name": "社区版收敛：屏蔽企业版设置入口 + 自研替代 (cn_no_enterprise)",
    "version": "20.0.1.0.0",
    "category": "Hidden/Tools",
    "author": "Custom (cn_no_enterprise)",
    "summary": "把库存/制造设置里只对企业版有意义的质量、条码、MPS 入口屏蔽掉，换成自研模块的扫码台、首件确认、排产等入口",
    "description": """
社区版收敛：屏蔽企业版设置入口 + 自研替代
=========================================

社区版没有 `quality_control`、`stock_barcode`、`mrp_mps` 这些企业版模块的源码，
但社区版 `stock` / `mrp` 的设置视图里仍然保留着这些开关，用 `widget="upgrade_boolean"`
渲染成「企业」徽标。用户点上去只会得到“升级企业版”的提示，容易误以为系统依赖企业版。

本模块做两件事：

1. **屏蔽**：移除库存设置里的「质量」`quality_control`、整块「条码」
   `barcode_setting_container`（条码扫描器 / 库存条形码数据库），
   移除制造设置里的「工单扫码」`process_mrp_barcodes`、「质量」`quality_control_mrp`，
   以及整块只有 MPS 的「计划」区块 `Planning`。
2. **顶替**：在原位置插入「替代方案」区块，直接给到自研模块的入口：

* 扫码作业 → `mes_pipeline` 扫码台 / 扫码枪配置（扫码枪即插即用、焦点常驻、自动提交、按岗位分配）
* 质量检验 → `mes_pipeline` 首件确认 + `cn_warehouse_qc` 不良品转库 / 盘点计划
* 生产计划 → `mes_shift_planning` 工序排产 / 排班计划（按上岗证与负荷选人）

不引入、也不依赖任何企业版模块：`depends` 只有社区模块与自研模块。
""",
    "depends": ["stock", "mrp", "mes_pipeline", "cn_warehouse_qc", "mes_shift_planning"],
    "data": ["views/res_config_settings_views.xml"],
    "installable": True,
    "application": False,
    "license": "LGPL-3",
}
