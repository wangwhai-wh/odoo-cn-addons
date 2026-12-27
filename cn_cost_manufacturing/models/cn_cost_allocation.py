# -*- coding: utf-8 -*-
from odoo import api, fields, models


class CnCostAllocation(models.Model):
    _name = "cn.cost.allocation"
    _description = "成本分摊行（联副产品按售价比例）"
    _order = "order_id, sequence, id"

    order_id = fields.Many2one(
        "cn.cost.order", string="成本归集单", required=True,
        ondelete="cascade", index=True)
    sequence = fields.Integer(string="序号", default=10)
    product_id = fields.Many2one("product.product", string="产品", required=True)
    qty = fields.Float(string="完工数量", digits="Product Unit of Measure", default=1.0)
    sale_price = fields.Float(string="预计售价", digits="Product Price", default=0.0)
    sales_value = fields.Float(
        string="售价金额", digits="Product Price",
        compute="_compute_sales_value", store=True)
    share_pct = fields.Float(string="分摊比例(%)", digits="Discount", default=0.0)
    allocated_cost = fields.Monetary(
        string="分摊成本", currency_field="currency_id", default=0.0)
    currency_id = fields.Many2one(
        "res.currency", string="币种",
        related="order_id.currency_id", store=True, readonly=True)
    note = fields.Char(string="说明")

    @api.depends("qty", "sale_price")
    def _compute_sales_value(self):
        for line in self:
            line.sales_value = round((line.qty or 0.0) * (line.sale_price or 0.0), 2)
