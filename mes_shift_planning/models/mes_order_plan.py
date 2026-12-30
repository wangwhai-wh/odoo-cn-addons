# -*- coding: utf-8 -*-
"""把排班结果挂到生产任务（工单工序）上，并把扫码实际时间回写做偏差对比"""
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class MesOrderProcessPlan(models.Model):
    _inherit = 'mes.order.process'

    # ---------------------------------------------------------------- 计划侧
    plan_date = fields.Date('计划日期', index=True)
    plan_shift_id = fields.Many2one('mes.shift', '计划班次', ondelete='set null')
    plan_workstation_id = fields.Many2one('mes.workstation', '计划岗位', ondelete='set null')
    plan_user_id = fields.Many2one('res.users', '计划人员', ondelete='set null')
    plan_schedule_id = fields.Many2one('mes.shift.schedule', '所属排班',
                                       ondelete='set null', index=True)
    plan_hours = fields.Float('计划工时', default=0.0, help='留 0 则按班次有效工时计算')
    planned_start = fields.Datetime('计划开始', compute='_compute_plan_window', store=True)
    planned_end = fields.Datetime('计划结束', compute='_compute_plan_window', store=True)

    # ---------------------------------------------------------------- 实际侧
    actual_start = fields.Datetime('实际开始', readonly=True)
    actual_end = fields.Datetime('实际结束', readonly=True)
    delay_hours = fields.Float('延期（小时）', compute='_compute_delay', store=True,
                               help='实际结束 - 计划结束，正数为延期，负数为提前')
    plan_state = fields.Selection([
        ('unplanned', '未排产'),
        ('planned', '已排产'),
        ('late', '已延期'),
        ('done', '已完成'),
        ('skipped', '已跳过'),
    ], '排产状态', compute='_compute_plan_state')
    is_late = fields.Boolean('是否延期', compute='_compute_plan_state')

    @api.depends('plan_date', 'plan_shift_id', 'plan_hours', 'plan_shift_id.duration_hours')
    def _compute_plan_window(self):
        for line in self:
            if line.plan_date and line.plan_shift_id:
                start, _stop = line.plan_shift_id._bounds(line.plan_date)
                hours = line.plan_hours or line.plan_shift_id.duration_hours or 0.0
                line.planned_start = start
                line.planned_end = start + timedelta(hours=hours)
            else:
                line.planned_start = False
                line.planned_end = False

    @api.depends('actual_end', 'planned_end')
    def _compute_delay(self):
        for line in self:
            if line.actual_end and line.planned_end:
                line.delay_hours = (line.actual_end - line.planned_end).total_seconds() / 3600.0
            else:
                line.delay_hours = 0.0

    @api.depends('state', 'plan_date', 'planned_end', 'actual_end')
    def _compute_plan_state(self):
        now = fields.Datetime.now()
        for line in self:
            if line.state == 'done':
                line.plan_state = 'done'
                line.is_late = bool(line.planned_end and line.actual_end
                                    and line.actual_end > line.planned_end)
            elif line.state == 'skipped':
                line.plan_state = 'skipped'
                line.is_late = False
            elif not line.plan_date:
                line.plan_state = 'unplanned'
                line.is_late = False
            elif line.planned_end and line.planned_end < now:
                line.plan_state = 'late'
                line.is_late = True
            else:
                line.plan_state = 'planned'
                line.is_late = False

    @api.constrains('plan_user_id', 'plan_date')
    def _check_plan_user_skill(self):
        """人 × 法：排产时就按上岗证校验，别等扫码才发现没资质。"""
        for line in self:
            if not line.plan_user_id:
                continue
            line._assert_skill(line.plan_user_id, line.process_id, line.plan_date)

    def _assert_skill(self, user, process=None, day=None):
        """校验人员资质：无资质记录放行（与扫码台口径一致），证过期或未授权则该工序拦下。"""
        self.ensure_one()
        process = process or self.process_id
        Skill = self.env['mes.operator.skill'].sudo()
        skill = Skill.search([('user_id', '=', user.id), ('active', '=', True)], limit=1)
        if not skill:
            return True
        if skill.valid_until and day and skill.valid_until < day:
            raise ValidationError(_('「%s」的上岗证已于 %s 过期，不能排到 %s 的工序「%s」。') % (
                user.name, fields.Date.to_string(skill.valid_until),
                fields.Date.to_string(day), process.name))
        if skill.process_ids and process not in skill.process_ids:
            raise ValidationError(_('「%s」的资质不包含工序「%s」，请改派有资质的人员。') % (
                user.name, process.name))
        return True

    # ------------------------------------------------------------------ 扫码回写
    def write(self, vals):
        res = super().write(vals)
        if vals.get('state') == 'done':
            now = vals.get('scan_date') or fields.Datetime.now()
            for line in self.filtered(lambda l: not l.actual_end):
                order_start = line.order_id.start_date or now
                super(MesOrderProcessPlan, line).write({
                    'actual_start': line.actual_start or order_start,
                    'actual_end': now,
                })
        return res

    def action_reset(self):
        res = super().action_reset()
        for line in self:
            line.write({'actual_start': False, 'actual_end': False})
        return res


class MesOrderPlan(models.Model):
    _inherit = 'mes.order'

    plan_line_count = fields.Integer('已排工序', compute='_compute_plan_summary', store=True)
    plan_summary = fields.Char('排产进度', compute='_compute_plan_summary', store=True)
    plan_start = fields.Datetime('计划开工', compute='_compute_plan_summary', store=True)
    plan_end = fields.Datetime('计划完工', compute='_compute_plan_summary', store=True)
    plan_late_count = fields.Integer('延期工序', compute='_compute_plan_late_count')

    @api.depends('line_ids.plan_date', 'line_ids.planned_start', 'line_ids.planned_end',
                 'line_ids.actual_end', 'line_ids.state')
    def _compute_plan_summary(self):
        for order in self:
            lines = order.line_ids
            planned = lines.filtered(lambda l: l.plan_date)
            order.plan_line_count = len(planned)
            order.plan_summary = '%s / %s' % (len(planned), len(lines))
            starts = [l.planned_start for l in planned if l.planned_start]
            ends = [l.planned_end for l in planned if l.planned_end]
            order.plan_start = min(starts) if starts else False
            order.plan_end = max(ends) if ends else False

    def _compute_plan_late_count(self):
        for order in self:
            order.plan_late_count = len(order.line_ids.filtered(lambda l: l.is_late))

    def action_open_shift_assign(self):
        """工单上的「排产」按钮：带上本单未过站的工序直接进排产向导。"""
        self.ensure_one()
        lines = self.line_ids.filtered(lambda l: l.state == 'pending')
        return {
            'type': 'ir.actions.act_window',
            'name': _('工序排产'),
            'res_model': 'mes.shift.assign.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_order_id': self.id,
                'default_line_ids': [(6, 0, lines.ids)],
            },
        }
