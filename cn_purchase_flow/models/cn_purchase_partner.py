# -*- coding: utf-8 -*-
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    cn_supplier_blocked = fields.Boolean(
        string="冻结供应商", default=False,
        help="冻结后禁止由请购单转采购订单。")
    cn_control_policy = fields.Selection(
        [("warn", "超额度仅警告"), ("block", "超额度阻止下单")],
        string="信用额度策略", default="warn")
    cn_control_note = fields.Text(string="冻结/内控说明")


class PurchaseOrder(models.Model):
    _inherit = "purchase.order"

    cn_purchase_request_id = fields.Many2one(
        "cn.purchase.request", string="采购请购单", index=True,
        copy=False, readonly=True)


class AccountMove(models.Model):
    _inherit = "account.move"

    cn_purchase_request_id = fields.Many2one(
        "cn.purchase.request", string="采购请购单", index=True,
        copy=False, readonly=True)
