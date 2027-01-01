# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError


class CnPurchaseRequest(models.Model):
    _name = "cn.purchase.request"
    _description = "采购请购单"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "date desc, id desc"

    name = fields.Char(string="编号", copy=False, default="/")
    company_id = fields.Many2one(
        "res.company", string="公司", required=True, index=True,
        default=lambda self: self.env.company)
    date = fields.Date(string="请购日期", required=True, index=True,
                       default=fields.Date.context_today)
    requested_by = fields.Many2one(
        "res.users", string="申请人", index=True,
        default=lambda self: self.env.user)
    department = fields.Char(string="部门")
    partner_id = fields.Many2one("res.partner", string="建议供应商", index=True)
    agreement_no = fields.Char(string="协议编号")
    note = fields.Text(string="备注")

    line_ids = fields.One2many(
        "cn.purchase.request.line", "request_id", string="请购明细", copy=True)
    amount_total = fields.Monetary(
        string="请购金额", currency_field="currency_id",
        compute="_compute_amount_total", store=True)

    state = fields.Selection(
        [("draft", "草稿"), ("approved", "已审批"), ("rejected", "已驳回"),
         ("converted", "已转采购订单")],
        string="状态", default="draft", required=True, tracking=True, copy=False)

    po_order_id = fields.Many2one(
        "purchase.order", string="采购订单", readonly=True, copy=False)
    prepay_amount = fields.Monetary(
        string="本次预付", currency_field="currency_id", default=0.0)
    prepay_move_id = fields.Many2one(
        "account.move", string="预付凭证", readonly=True, copy=False)
    move_ids = fields.One2many(
        "account.move", "cn_purchase_request_id", string="相关凭证", readonly=True)

    account_prepay_id = fields.Many2one(
        "account.account", string="预付账款科目",
        domain="[('account_type', 'in', ('asset_current', 'liability_current'))]")
    account_bank_id = fields.Many2one(
        "account.account", string="银行存款科目",
        domain="[('account_type', '=', 'asset_current')]")
    journal_id = fields.Many2one(
        "account.journal", string="付款日记账",
        domain="[('type', 'in', ('bank', 'cash'))]")
    currency_id = fields.Many2one(
        "res.currency", string="币种",
        related="company_id.currency_id", store=True, readonly=True)

    @api.depends("line_ids.amount")
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = round(sum(l.amount for l in rec.line_ids), 2)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "/") == "/":
                vals["name"] = self.env["ir.sequence"].next_by_code(
                    "cn.purchase.request") or "/"
            if not vals.get("account_prepay_id"):
                vals["account_prepay_id"] = (self._find_account("1123").id or False)
        return super().create(vals_list)

    def _find_account(self, code):
        return self.env["account.account"].search([("code", "=", code)], limit=1)

    # ------------------------------------------------------------------
    # 供应商内控：冻结 / 信用额度（警告或阻止）
    # ------------------------------------------------------------------
    def _check_partner_control(self):
        for rec in self:
            partner = rec.partner_id
            if not partner:
                raise UserError("请购单必须选择建议供应商后再审批。")
            if getattr(partner, "cn_supplier_blocked", False):
                raise UserError(
                    "供应商「%s」已被冻结（%s），禁止转采购订单。"
                    % (partner.display_name,
                       partner.cn_control_note or "无说明"))
            limit = getattr(partner, "credit_limit", 0.0) or 0.0
            used = getattr(partner, "credit", 0.0) or 0.0
            policy = getattr(partner, "cn_control_policy", "warn")
            if limit > 0.0 and (used + rec.amount_total) > limit:
                msg = ("供应商「%s」信用额度 %.2f，已用 %.2f，本单 %.2f 超出额度。"
                       % (partner.display_name, limit, used, rec.amount_total))
                if policy == "block":
                    raise UserError(msg + " 当前策略为阻止下单。")
                rec.message_post(body=("【信用预警】" + msg + " 当前策略为仅警告。"))

    def action_approve(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError("只有草稿状态的请购单可以审批。")
            if not rec.line_ids:
                raise UserError("请购单至少需要一条明细行。")
            rec._check_partner_control()
            rec.state = "approved"
        return True

    def action_reject(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError("只有草稿状态的请购单可以驳回；已审批或已转采购订单的单据不能直接驳回。")
            if rec.po_order_id:
                raise UserError("该请购单已生成采购订单，请先处理采购订单。")
            rec.state = "rejected"
        return True

    # ------------------------------------------------------------------
    # 转采购订单
    # ------------------------------------------------------------------
    def action_to_po(self):
        PurchaseOrder = self.env["purchase.order"]
        for rec in self:
            if rec.state != "approved":
                raise UserError("仅「已审批」的请购单可以转采购订单。")
            if rec.po_order_id:
                raise UserError("该请购单已生成采购订单，请勿重复转单。")
            rec._check_partner_control()
            order_lines = [(0, 0, {
                "product_id": line.product_id.id,
                "product_qty": line.qty,
                "price_unit": line.price_unit,
                "name": line.remark or line.product_id.display_name,
                "date_planned": line.date_need or rec.date,
            }) for line in rec.line_ids if line.product_id]
            if not order_lines:
                raise UserError("请购明细缺少有效物料，无法转采购订单。")
            po = PurchaseOrder.create({
                "partner_id": rec.partner_id.id,
                "date_order": rec.date,
                "order_line": order_lines,
                "note": rec.note,
                "cn_purchase_request_id": rec.id,
            })
            rec.po_order_id = po.id
            rec.state = "converted"
            rec.message_post(body="已转采购订单：%s" % po.name)
        return True

    # ------------------------------------------------------------------
    # 预付款凭证
    # ------------------------------------------------------------------
    def _prepare_journal(self):
        self.ensure_one()
        journal = self.journal_id or self.env["account.journal"].search([
            ("type", "in", ("bank", "cash")),
            ("company_id", "=", self.company_id.id),
        ], limit=1)
        if not journal:
            raise UserError("没有可用的银行/现金日记账，无法生成预付凭证。")
        return journal

    def _voucher_needs_review(self, move):
        self.ensure_one()
        if "cn_reviewed_by" not in move._fields:
            return False
        company = self.company_id
        if not getattr(company, "cn_require_voucher_review", False):
            return False
        return not move.cn_reviewed_by

    def action_prepay(self):
        for rec in self:
            if rec.state != "converted":
                raise UserError("只有已转采购订单的请购单可以登记预付款。")
            amount = round(rec.prepay_amount or 0.0, 2)
            if amount <= 0.0:
                raise UserError("请先填写本次预付金额。")
            # 已生成（含待审核草稿）的预付凭证都占用额度，防止审核期间重复提交/超额预付。
            # 上限优先取采购订单含税总额，无 PO 时退回请购不含税合计。
            base_amount = rec.po_order_id.amount_total if rec.po_order_id else rec.amount_total
            if base_amount:
                used = sum(rec.move_ids.filtered(
                    lambda m: m.state in ("draft", "posted")
                ).mapped("amount_total"))
                if used + amount > base_amount + 0.01:
                    raise UserError(
                        "预付超额：合同/订单总额 %s，已生成预付凭证 %s，本次拟预付 %s，"
                        "累计不能超过总额。" % (base_amount, used, amount))
            if not rec.account_prepay_id:
                raise UserError("缺少预付账款科目配置。")
            if not rec.account_bank_id:
                bank_journal = self._prepare_journal()
                rec.account_bank_id = bank_journal.default_account_id.id or False
            if not rec.account_bank_id:
                raise UserError("缺少银行存款科目配置。")
            journal = self._prepare_journal()
            move = self.env["account.move"].create({
                "move_type": "entry",
                "journal_id": journal.id,
                "date": rec.date,
                "ref": "%s 预付款" % (rec.name or rec.id),
                "cn_purchase_request_id": rec.id,
                "line_ids": [
                    (0, 0, {"name": "%s 预付" % rec.name,
                            "account_id": rec.account_prepay_id.id,
                            "partner_id": rec.partner_id.id,
                            "debit": amount, "credit": 0.0}),
                    (0, 0, {"name": "%s 预付" % rec.name,
                            "account_id": rec.account_bank_id.id,
                            "partner_id": rec.partner_id.id,
                            "debit": 0.0, "credit": amount}),
                ],
            })
            if not rec._voucher_needs_review(move) and move.state == "draft":
                move.action_post()
            rec.prepay_move_id = move.id
        return True

    def action_view_po(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "采购订单",
            "res_model": "purchase.order",
            "view_mode": "list,form",
            "res_id": self.po_order_id.id,
            "context": {"create": False},
        }

    def action_view_moves(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "相关凭证",
            "res_model": "account.move",
            "view_mode": "list,form",
            "domain": [("cn_purchase_request_id", "=", self.id)],
            "context": {"create": False},
        }


class CnPurchaseRequestLine(models.Model):
    _name = "cn.purchase.request.line"
    _description = "请购明细行"

    request_id = fields.Many2one(
        "cn.purchase.request", string="请购单", ondelete="cascade", index=True)
    sequence = fields.Integer(string="序号", default=10)
    product_id = fields.Many2one("product.product", string="物料", required=True)
    qty = fields.Float(string="数量", digits="Product Unit of Measure", default=1.0)
    price_unit = fields.Monetary(
        string="预估单价", currency_field="currency_id", default=0.0)
    amount = fields.Monetary(
        string="金额", currency_field="currency_id",
        compute="_compute_amount", store=True)
    date_need = fields.Date(string="需求日期")
    remark = fields.Char(string="备注")
    currency_id = fields.Many2one(
        "res.currency", string="币种",
        related="request_id.currency_id", store=True, readonly=True)

    @api.depends("qty", "price_unit")
    def _compute_amount(self):
        for line in self:
            line.amount = round((line.qty or 0.0) * (line.price_unit or 0.0), 2)
