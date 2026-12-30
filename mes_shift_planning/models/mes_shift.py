# -*- coding: utf-8 -*-
"""班次：把一天切成可排班的时段（支持跨天班）"""
from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models


class MesShift(models.Model):
    _name = 'mes.shift'
    _description = '生产班次'
    _order = 'sequence, id'

    name = fields.Char('班次名称', required=True)
    code = fields.Char('班次编码', index=True)
    sequence = fields.Integer('顺序', default=10)
    hour_from = fields.Float('开始时间', required=True, default=8.0,
                             help='24 小时制小时数，8.5 表示 08:30')
    hour_to = fields.Float('结束时间', required=True, default=20.0,
                           help='小于开始时间视为跨天，如 20.0 表示次日 08:00')
    break_minutes = fields.Integer('休息（分钟）', default=60)
    crossover = fields.Boolean('跨天', compute='_compute_hours', store=True)
    duration_hours = fields.Float('有效工时', compute='_compute_hours', store=True,
                                  help='(结束 - 开始) 扣掉休息时长')
    color = fields.Integer('颜色')
    note = fields.Text('说明')
    active = fields.Boolean('启用', default=True)
    company_id = fields.Many2one('res.company', '公司', default=lambda self: self.env.company)
    schedule_count = fields.Integer('排班数', compute='_compute_schedule_count')
    display_name = fields.Char('名称', compute='_compute_display_name')

    _code_uniq = models.Constraint('unique(company_id, code)', '同一公司内班次编码不能重复')

    @api.depends('hour_from', 'hour_to', 'break_minutes')
    def _compute_hours(self):
        for rec in self:
            span = (rec.hour_to or 0.0) - (rec.hour_from or 0.0)
            if span <= 0:
                span += 24
            rec.crossover = (rec.hour_to or 0.0) <= (rec.hour_from or 0.0)
            rec.duration_hours = max(span - (rec.break_minutes or 0) / 60.0, 0.0)

    def _compute_schedule_count(self):
        Schedule = self.env['mes.shift.schedule']
        for rec in self:
            rec.schedule_count = Schedule.search_count([('shift_id', '=', rec.id)])

    @api.depends('name', 'hour_from', 'hour_to')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = '%s (%s-%s)' % (
                rec.name or '',
                self._fmt_hour(rec.hour_from),
                self._fmt_hour(rec.hour_to))

    # ------------------------------------------------------------------ 时间窗
    def _bounds(self, day):
        """给定排班日期，返回该班次的起止时刻（UTC naive，供 Datetime 字段使用）。

        班次时间按用户时区解释：早班 08:00 就是用户本地的 08:00；
        跨天班（如 20:00→08:00）结束时刻落到次日。
        """
        self.ensure_one()
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        base = tz.localize(datetime.combine(day, time(0, 0)))
        start_local = base + timedelta(hours=self.hour_from or 0.0)
        end_local = base + timedelta(hours=self.hour_to or 0.0)
        if self.crossover:
            end_local += timedelta(days=1)
        return (start_local.astimezone(pytz.utc).replace(tzinfo=None),
                end_local.astimezone(pytz.utc).replace(tzinfo=None))

    @api.model
    def _fmt_hour(self, value):
        value = value or 0.0
        return '%02d:%02d' % (int(value), int(round((value - int(value)) * 60)))
