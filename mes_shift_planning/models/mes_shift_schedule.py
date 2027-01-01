# -*- coding: utf-8 -*-
"""排班：日期 + 班次 + 岗位 + 上岗人员，并承载当天排入的工序任务"""
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MesShiftSchedule(models.Model):
    _name = 'mes.shift.schedule'
    _description = '生产排班'
    _inherit = ['mail.thread']
    _order = 'date desc, shift_id, workstation_id, id'
    _rec_name = 'display_name'

    display_name = fields.Char('排班', compute='_compute_display_name', store=True)
    date = fields.Date('排班日期', required=True, index=True,
                       default=fields.Date.context_today)
    shift_id = fields.Many2one('mes.shift', '班次', required=True, ondelete='restrict')
    department_id = fields.Many2one('mes.department', '车间 / 部门')
    workstation_id = fields.Many2one('mes.workstation', '岗位', ondelete='set null', index=True)
    user_id = fields.Many2one('res.users', '上岗人员', required=True, ondelete='restrict', index=True)
    company_id = fields.Many2one('res.company', '公司', default=lambda self: self.env.company)
    state = fields.Selection([
        ('draft', '草稿'),
        ('published', '已发布'),
        ('done', '已完成'),
        ('cancelled', '已取消'),
    ], '状态', default='draft', required=True, tracking=True)

    start_dt = fields.Datetime('开始', compute='_compute_window', store=True)
    stop_dt = fields.Datetime('结束', compute='_compute_window', store=True)
    planned_hours = fields.Float('班次工时', compute='_compute_window', store=True)

    task_ids = fields.One2many('mes.order.process', 'plan_schedule_id', '排入工序')
    task_count = fields.Integer('工序数', compute='_compute_load', store=True)
    load_hours = fields.Float('已排工时', compute='_compute_load', store=True)
    utilization = fields.Float('负荷(%)', compute='_compute_load', store=True)
    note = fields.Text('备注')

    _shift_user_uniq = models.Constraint(
        'unique(date, shift_id, user_id, company_id)',
        '同一人在同一天同一班次只能排一条排班')

    @api.depends('date', 'shift_id', 'user_id', 'workstation_id', 'shift_id.name')
    def _compute_display_name(self):
        for rec in self:
            parts = []
            if rec.date:
                parts.append(fields.Date.to_string(rec.date))
            if rec.shift_id:
                parts.append(rec.shift_id.name)
            if rec.workstation_id:
                parts.append(rec.workstation_id.name)
            if rec.user_id:
                parts.append(rec.user_id.name)
            rec.display_name = ' / '.join(parts) or '新排班'

    @api.depends('date', 'shift_id')
    def _compute_window(self):
        for rec in self:
            if rec.date and rec.shift_id:
                start, stop = rec.shift_id._bounds(rec.date)
                rec.start_dt = start
                rec.stop_dt = stop
                rec.planned_hours = rec.shift_id.duration_hours
            else:
                rec.start_dt = False
                rec.stop_dt = False
                rec.planned_hours = 0.0

    @api.depends('task_ids', 'task_ids.plan_hours', 'planned_hours')
    def _compute_load(self):
        for rec in self:
            tasks = rec.task_ids
            rec.task_count = len(tasks)
            rec.load_hours = sum(t.plan_hours or 0.0 for t in tasks)
            rec.utilization = (rec.load_hours / rec.planned_hours * 100.0) if rec.planned_hours else 0.0

    @api.constrains('date', 'shift_id', 'user_id', 'company_id')
    def _check_unique_shift_user(self):
        """写入前的重复排班校验，把数据库唯一约束转成中文提示。

        与唯一索引 (date, shift_id, user_id, company_id) 口径保持一致（不区分
        排班状态）；并发写入的竞态仍由数据库约束兜底。
        """
        for rec in self:
            if not (rec.date and rec.shift_id and rec.user_id):
                continue
            duplicate = self.search_count([
                ('date', '=', rec.date),
                ('shift_id', '=', rec.shift_id.id),
                ('user_id', '=', rec.user_id.id),
                ('company_id', '=', rec.company_id.id),
                ('id', '!=', rec.id),
            ])
            if duplicate:
                raise UserError(_('同一员工在同一天的同一班次已存在排班，请勿重复安排。'))

    # ------------------------------------------------------------------ 取或建
    @api.model
    def _get_or_create(self, date, shift, workstation=None, user=None, department=None):
        """排产生成排班时要能复用同一条，避免重复排同一个人同一班。"""
        if not (date and shift and user):
            return self.browse()
        domain = [('date', '=', date), ('shift_id', '=', shift.id),
                  ('user_id', '=', user.id),
                  ('company_id', '=', self.env.company.id)]
        schedule = self.search(domain, limit=1)
        if not schedule:
            schedule = self.create({
                'date': date,
                'shift_id': shift.id,
                'user_id': user.id,
                'workstation_id': workstation.id if workstation else False,
                'department_id': department.id if department else False,
            })
        elif workstation and not schedule.workstation_id:
            schedule.workstation_id = workstation.id
        return schedule

    # ------------------------------------------------------------------ 动作
    def action_publish(self):
        for rec in self:
            if rec.state != 'draft':
                continue
            rec.state = 'published'
        return True

    def action_done(self):
        for rec in self:
            rec.state = 'done'
        return True

    def action_cancel(self):
        for rec in self:
            if rec.task_ids.filtered(lambda t: t.state == 'done'):
                raise UserError(_('该排班下已有工序过站完成，不能取消。'))
            rec.write({'state': 'cancelled'})
            rec.task_ids.write({'plan_schedule_id': False})
        return True

    def action_view_tasks(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('排班工序'),
            'res_model': 'mes.order.process',
            'view_mode': 'list,form',
            'domain': [('plan_schedule_id', '=', self.id)],
            'context': {'default_plan_schedule_id': self.id},
        }
