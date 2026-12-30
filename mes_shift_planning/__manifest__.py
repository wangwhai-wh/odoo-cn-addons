# -*- coding: utf-8 -*-
{
    "name": "生产计划与排班 (mes_shift_planning)",
    "version": "20.0.1.0.0",
    "category": "Manufacturing/Manufacturing",
    "summary": "班次 → 排班 → 工序计划 → 扫码回写实际：把生产任务排到人、岗位与班次上",
    "description": """
生产计划与排班
===============

把 MES 的 27 道工序任务排到「哪一天、哪个班次、哪个岗位、哪个人」上，并跟踪计划与实际偏差。

* 班次：开始/结束时间、跨天班（20:00→次日 08:00）、休息时长、有效工时；
* 排班：日期 + 班次 + 岗位 + 上岗人员，同一人同班次不可重复排；
  支持草稿/已发布/已完成/已取消，日历视图按班次看人；
* 工序计划：工序明细上直接挂计划日期、班次、岗位、人员、计划开始/结束、计划工时，
  延期（实际结束晚于计划结束）自动算小时数并标红；
* 批量排产：从工单或工序列表多选，按资质与当日负荷自动选人，无资质/证过期直接拦下；
* 衔接生产任务：扫码过站时自动回写实际开始/结束，工单表单上直接看排产进度与偏差。
    """,
    "author": "Custom (mes_shift_planning)",
    "license": "LGPL-3",
    "depends": ["mes_pipeline", "mrp", "mail"],
    "data": [
        "security/mes_planning_security.xml",
        "security/ir.access.csv",
        "data/mes_shift_data.xml",
        "views/mes_shift_views.xml",
        "views/mes_schedule_views.xml",
        "views/mes_order_plan_views.xml",
        "wizard/mes_shift_assign_views.xml",
        "views/mes_planning_menus.xml",
    ],
    "installable": True,
    "application": False,
}
