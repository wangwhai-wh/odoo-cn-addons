# -*- coding: utf-8 -*-
"""排产向导：把选中的工序批量排到 日期+班次+岗位+人员，并自动落排班条目"""
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class MesShiftAssignWizard(models.TransientModel):
    _name = 'mes.shift.assign.wizard'
    _description = '工序排产'

    order_id = fields.Many2one('mes.order', '生产订单')
    line_ids = fields.Many2many(
        'mes.order.process', 'mes_shift_assign_line_rel', 'wizard_id', 'line_id',
        string='待排工序', domain="[('state', '=', 'pending')]")
    date = fields.Date('计划日期', required=True, default=fields.Date.context_today)
    shift_id = fields.Many2one('mes.shift', '班次', required=True)
    workstation_id = fields.Many2one('mes.workstation', '岗位',
                                    help='留空则按每道工序已配置的岗位自动带出')
    user_id = fields.Many2one('res.users', '上岗人员',
                              help='留空且勾选自动选人时，按资质与当日负荷挑人')
    auto_user = fields.Boolean('按资质与负荷自动选人', default=True)
    hours_per_line = fields.Float('每道工序计划工时', help='留 0 则用班次有效工时')
    publish = fields.Boolean('同时发布排班', default=True)
    note = fields.Text('备注')

    # ------------------------------------------------------------------ 选人
    def _candidate_users(self, line):
        """岗位在岗人员中，资质覆盖该工序且上岗证未过期的人。"""
        workstation = self.workstation_id or (line.process_id.workstation_ids[:1])
        users = workstation.user_ids if workstation else self.env['res.users']
        Skill = self.env['mes.operator.skill'].sudo()
        result = self.env['res.users']
        for user in users:
            skill = Skill.search([('user_id', '=', user.id), ('active', '=', True)], limit=1)
            if not skill:
                result |= user
                continue
            if skill.valid_until and skill.valid_until < self.date:
                continue
            if skill.process_ids and line.process_id not in skill.process_ids:
                continue
            result |= user
        return result

    def _pick_user(self, line):
        candidates = self._candidate_users(line)
        if not candidates:
            raise UserError(_('工序「%s」在岗位「%s」下没有可用的合格人员：'
                              '请先在人员资质里授权该工序，或指定人员。') % (
                line.process_id.name,
                (self.workstation_id or line.process_id.workstation_ids[:1]).name or '-'))
        Task = self.env['mes.order.process']
        best, best_load = False, None
        for user in candidates:
            load = Task.search_count([
                ('plan_date', '=', self.date),
                ('plan_shift_id', '=', self.shift_id.id),
                ('plan_user_id', '=', user.id),
            ])
            if best_load is None or load < best_load:
                best, best_load = user, load
        return best

    # ------------------------------------------------------------------ 执行
    def action_assign(self):
        self.ensure_one()
        lines = self.line_ids
        if not lines and self.order_id:
            lines = self.order_id.line_ids.filtered(lambda l: l.state == 'pending')
        if not lines:
            raise UserError(_('请至少选择一道待排工序。'))
        Schedule = self.env['mes.shift.schedule']
        errors = []
        plan = []
        # 第一轮：先校验完再落库，避免写一半失败留脏数据
        for line in lines:
            workstation = self.workstation_id or line.process_id.workstation_ids[:1]
            user = self.user_id
            if not user:
                if not self.auto_user:
                    errors.append(_('工序「%s」没有指定人员，请选择上岗人员或勾选自动选人。')
                                  % line.process_id.name)
                    continue
                try:
                    user = self._pick_user(line)
                except UserError as exc:
                    errors.append(str(exc))
                    continue
            try:
                line._assert_skill(user, line.process_id, self.date)
            except UserError as exc:
                errors.append(str(exc))
                continue
            plan.append((line, workstation, user))
        if errors:
            raise UserError(_('有 %s 道工序不满足排产条件，本次未写入任何计划：\n- %s') % (
                len(errors), '\n- '.join(errors)))

        # 第二轮：落排班 + 写工序计划
        for line, workstation, user in plan:
            schedule = Schedule._get_or_create(
                self.date, self.shift_id, workstation, user,
                department=None)
            if self.publish and schedule.state == 'draft':
                schedule.state = 'published'
            line.write({
                'plan_date': self.date,
                'plan_shift_id': self.shift_id.id,
                'plan_workstation_id': workstation.id if workstation else False,
                'plan_user_id': user.id,
                'plan_schedule_id': schedule.id,
                'plan_hours': self.hours_per_line or 0.0,
            })
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('排产完成'),
                'message': _('已排 %s 道工序到 %s %s。') % (
                    len(lines), fields.Date.to_string(self.date), self.shift_id.name),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
