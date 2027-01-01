# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError


class CnCostOrder(models.Model):
    _name = "cn.cost.order"
    _description = "制造成本归集单"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    name = fields.Char(string="编号", copy=False, default="/")
    mrp_production_id = fields.Many2one(
        "mrp.production", string="生产工单", ondelete="set null", index=True)
    company_id = fields.Many2one(
        "res.company", string="公司", required=True, index=True,
        default=lambda self: self.env.company)
    date = fields.Date(string="成本归属日期", required=True, index=True,
                       default=fields.Date.context_today)
    product_id = fields.Many2one(
        "product.product", string="主产品",
        related="mrp_production_id.product_id", store=True, readonly=True)
    bom_id = fields.Many2one(
        "mrp.bom", string="BOM",
        related="mrp_production_id.bom_id", store=True, readonly=True)
    qty_producing = fields.Float(string="完工数量", digits="Product Unit of Measure")
    work_hours = fields.Float(string="工时(小时)", digits="Product Unit of Measure")

    direct_material = fields.Monetary(
        string="直接材料", currency_field="currency_id", default=0.0)
    direct_labor = fields.Monetary(
        string="直接人工", currency_field="currency_id", default=0.0)
    overhead = fields.Monetary(
        string="制造费用", currency_field="currency_id", default=0.0,
        help="间接人工、折旧、能耗等待分摊到工单的制造费用。")
    total_cost = fields.Monetary(
        string="归集总成本", currency_field="currency_id",
        compute="_compute_totals", store=True)
    finished_cost = fields.Monetary(
        string="完工结转成本", currency_field="currency_id", default=0.0)
    wip_cost = fields.Monetary(
        string="在产品成本", currency_field="currency_id",
        compute="_compute_totals", store=True)

    allocation_line_ids = fields.One2many(
        "cn.cost.allocation", "order_id", string="分摊明细", copy=True)
    move_ids = fields.One2many(
        "account.move", "cn_cost_order_id", string="成本凭证", readonly=True)
    move_count = fields.Integer(string="凭证数", compute="_compute_move_count")

    state = fields.Selection(
        [("draft", "草稿"), ("colocated", "已归集"), ("posted", "已结转")],
        string="状态", default="draft", required=True, tracking=True, copy=False)

    account_raw_id = fields.Many2one(
        "account.account", string="原材料科目",
        domain="[('account_type', '=', 'asset_current')]")
    account_wip_id = fields.Many2one(
        "account.account", string="生产成本科目",
        domain="[('account_type', 'in', ('asset_current', 'expense_direct_cost'))]")
    account_overhead_id = fields.Many2one(
        "account.account", string="制造费用科目",
        domain="[('account_type', 'in', ('asset_current', 'expense_direct_cost'))]")
    account_finished_id = fields.Many2one(
        "account.account", string="库存商品科目",
        domain="[('account_type', '=', 'asset_current')]")
    account_labor_id = fields.Many2one(
        "account.account", string="应付职工薪酬科目",
        domain="[('account_type', 'in', ('liability_current', 'liability_payable'))]")
    account_overhead_src_id = fields.Many2one(
        "account.account", string="制费来源科目",
        help="制造费用归集的对方科目（薪酬/折旧/能耗等），默认应付职工薪酬。",
        domain="[('account_type', 'in', ('liability_current', 'liability_payable', 'asset_fixed'))]")
    journal_id = fields.Many2one(
        "account.journal", string="成本结转日记账",
        domain="[('type', '=', 'general')]")
    note = fields.Text(string="备注")
    currency_id = fields.Many2one(
        "res.currency", string="币种",
        related="company_id.currency_id", store=True, readonly=True)

    # ------------------------------------------------------------------
    # 计算
    # ------------------------------------------------------------------
    @api.depends("direct_material", "direct_labor", "overhead", "finished_cost")
    def _compute_totals(self):
        for rec in self:
            rec.total_cost = round(
                (rec.direct_material or 0.0) + (rec.direct_labor or 0.0)
                + (rec.overhead or 0.0), 2)
            rec.wip_cost = round(rec.total_cost - (rec.finished_cost or 0.0), 2)

    @api.depends("move_ids")
    def _compute_move_count(self):
        for rec in self:
            rec.move_count = len(rec.move_ids)

    # ------------------------------------------------------------------
    # 默认值 / 创建
    # ------------------------------------------------------------------
    def _find_account(self, code, company_id=None):
        return self.env["account.account"].search([
            ("code", "=", code),
        ], limit=1)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") == "/":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cn.cost.order") or "/"
            company_id = vals.get("company_id") or self.env.company.id
            if not vals.get("account_wip_id"):
                vals["account_wip_id"] = (self._find_account("5001", company_id).id or False)
            if not vals.get("account_overhead_id"):
                vals["account_overhead_id"] = (self._find_account("5101", company_id).id or False)
            if not vals.get("account_finished_id"):
                vals["account_finished_id"] = (self._find_account("1405", company_id).id or False)
            if not vals.get("account_raw_id"):
                vals["account_raw_id"] = (self._find_account("1403", company_id).id or False)
            if not vals.get("account_labor_id"):
                vals["account_labor_id"] = (self._find_account("2211.01", company_id).id or False)
            if not vals.get("account_overhead_src_id"):
                vals["account_overhead_src_id"] = (self._find_account("2211.01", company_id).id or False)
        return super().create(vals_list)

    @api.onchange("mrp_production_id")
    def _onchange_mo(self):
        mo = self.mrp_production_id
        if not mo:
            return
        self.qty_producing = mo.product_qty or 0.0
        self.work_hours = mo.duration or 0.0

    # ------------------------------------------------------------------
    # 归集：直接材料取自领料完工的 stock.move 估价
    # ------------------------------------------------------------------
    def action_collect(self):
        for rec in self:
            if rec.state == "posted":
                raise UserError("成本归集单 %s 已结转，不能重新归集材料。" % (rec.name or rec.id))
            if not rec.mrp_production_id:
                raise UserError("请先关联生产工单，再归集材料成本。")
            moves = self.env["stock.move"].search([
                ("raw_material_production_id", "=", rec.mrp_production_id.id),
                ("state", "=", "done"),
            ])
            material = sum(abs(m.value or 0.0) for m in moves)
            rec.direct_material = round(material, 2)
            if rec.state == "draft":
                rec.state = "colocated"
        return True

    # ------------------------------------------------------------------
    # 分摊：联副产品按预计售价（售价 × 数量）比例分摊归集总成本
    # ------------------------------------------------------------------
    def action_allocate(self):
        for rec in self:
            lines = rec.allocation_line_ids.filtered(lambda l: l.product_id)
            if not lines:
                raise UserError("请先在分摊明细中加入联产品/副产品。")
            total_value = sum(l.sales_value for l in lines)
            if total_value <= 0.0:
                raise UserError("分摊明细的售价金额合计必须大于 0。")
            total_cost = rec.total_cost
            allocated = 0.0
            for index, line in enumerate(lines):
                if index == len(lines) - 1:
                    # 尾差归入最后一行，避免四舍五入导致合计不等
                    amount = round(total_cost - allocated, 2)
                else:
                    amount = round(total_cost * line.sales_value / total_value, 2)
                    allocated += amount
                line.write({
                    "share_pct": round(line.sales_value / total_value * 100.0, 4),
                    "allocated_cost": amount,
                })
            rec.finished_cost = total_cost
        return True

    # ------------------------------------------------------------------
    # 凭证生成
    # ------------------------------------------------------------------
    def _prepare_journal(self):
        self.ensure_one()
        journal = self.journal_id or self.env["account.journal"].search([
            ("type", "=", "general"),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if not journal:
            raise UserError("没有可用的杂项日记账，无法生成成本凭证。")
        return journal

    def _voucher_needs_review(self, move):
        """兼容 l10n_cn_plus：启用中国凭证审核时，凭证须他人审核后记账。"""
        self.ensure_one()
        if "cn_reviewed_by" not in move._fields:
            return False
        company = self.company_id
        if not getattr(company, "cn_require_voucher_review", False):
            return False
        return not move.cn_reviewed_by

    def _make_move(self, label, lines):
        self.ensure_one()
        journal = self._prepare_journal()
        move = self.env["account.move"].create({
            "move_type": "entry",
            "journal_id": journal.id,
            "date": self.date,
            "ref": label,
            "cn_cost_order_id": self.id,
            "line_ids": [
                (0, 0, {"name": label, "account_id": acc,
                        "debit": d, "credit": c})
                for acc, d, c in lines
            ],
        })
        if not self._voucher_needs_review(move):
            if move.state == "draft":
                move.action_post()
        return move

    def action_post(self):
        for rec in self:
            if rec.state == "posted":
                raise UserError("成本归集单 %s 已结转，不能重复生成凭证。" % (rec.name or rec.id))
            if not rec.account_wip_id or not rec.account_finished_id:
                raise UserError("缺少生产成本或库存商品科目配置。")
            # 已生成过凭证（可能仍在审核/记账）：不重复建单，只尝试同步状态
            existing = rec.move_ids.filtered(lambda m: m.state != "cancel")
            if existing:
                rec._sync_posted_state()
                if rec.state != "posted":
                    raise UserError(
                        "成本归集单 %s 的结转凭证已生成，正在审核/记账中，请勿重复提交；"
                        "待凭证全部过账后点「同步凭证状态」。" % (rec.name or rec.id))
                continue
            material = round(rec.direct_material or 0.0, 2)
            labor = round(rec.direct_labor or 0.0, 2)
            overhead = round(rec.overhead or 0.0, 2)
            moves = []

            # 1. 成本归集：材料投产 / 人工归集 / 制造费用归集
            collect_lines = []
            if material > 0.0:
                if not rec.account_raw_id:
                    raise UserError("缺少原材料科目配置。")
                collect_lines.append((rec.account_wip_id.id, material, 0.0))
                collect_lines.append((rec.account_raw_id.id, 0.0, material))
            if labor > 0.0:
                if not rec.account_labor_id:
                    raise UserError("缺少应付职工薪酬科目配置。")
                collect_lines.append((rec.account_wip_id.id, labor, 0.0))
                collect_lines.append((rec.account_labor_id.id, 0.0, labor))
            if overhead > 0.0:
                if not rec.account_overhead_id:
                    raise UserError("缺少制造费用科目配置。")
                if not rec.account_overhead_src_id:
                    raise UserError("缺少制费来源科目配置。")
                collect_lines.append((rec.account_overhead_id.id, overhead, 0.0))
                collect_lines.append((rec.account_overhead_src_id.id, 0.0, overhead))
            if collect_lines:
                moves.append(rec._make_move(
                    "%s 成本归集" % (rec.name or rec.id), collect_lines))

            # 2. 制造费用分摊结转：借 生产成本 / 贷 制造费用
            if overhead > 0.0:
                moves.append(rec._make_move(
                    "%s 制造费用分摊" % (rec.name or rec.id),
                    [(rec.account_wip_id.id, overhead, 0.0),
                     (rec.account_overhead_id.id, 0.0, overhead)]))

            # 3. 完工入库结转：借 库存商品 / 贷 生产成本
            finished = round(rec.finished_cost or 0.0, 2)
            if finished > 0.0:
                moves.append(rec._make_move(
                    "%s 完工入库结转" % (rec.name or rec.id),
                    [(rec.account_finished_id.id, finished, 0.0),
                     (rec.account_wip_id.id, 0.0, finished)]))
            if moves and all(m.state == "posted" for m in moves):
                rec.state = "posted"
            elif moves:
                rec.message_post(body=(
                    "结转凭证已生成。当前启用了凭证审核，需审核并过账后，"
                    "点「同步凭证状态」完成本单结转。"))
        return True

    def action_sync_posted(self):
        """凭证审核/过账后，把全部凭证已 posted 的成本单同步为已结转。"""
        for rec in self:
            rec._sync_posted_state()
        return True

    def _sync_posted_state(self):
        for rec in self:
            moves = rec.move_ids.filtered(lambda m: m.state != "cancel")
            if moves and all(m.state == "posted" for m in moves):
                rec.state = "posted"

    def action_view_moves(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "成本凭证",
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("cn_cost_order_id", "=", self.id)],
            "context": {"create": False},
        }


class AccountMove(models.Model):
    _inherit = "account.move"

    cn_cost_order_id = fields.Many2one(
        "cn.cost.order", string="制造成本归集单", index=True,
        copy=False, readonly=True)
