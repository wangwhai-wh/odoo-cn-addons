# -*- coding: utf-8 -*-
"""盘点 / 不良品 / 退供应商 / 报废 全链路实库演示"""
from odoo.exceptions import UserError

def L(x):
    return env.ref('cn_warehouse_qc.' + x)

def step(msg):
    print('\n=== %s ===' % msg)

def guard(fn, label):
    try:
        fn()
        print('[意外通过]', label)
    except UserError as e:
        print('[按预期拦截]', label, '->', e.args[0].splitlines()[0])

def qty(product, location):
    return sum(env['stock.quant'].search([
        ('product_id', '=', product.id), ('location_id', '=', location.id)]).mapped('quantity'))

al = env['product.product'].search([('default_code', '=', 'RM-AL6061')], limit=1)
fa = env['product.product'].search([('default_code', '=', 'FG-FA100')], limit=1)
rm_stock = env.ref('cn_warehouse.loc_rm_stock')
fg_stock = env.ref('cn_warehouse.loc_fg_stock')
nc_stock, nc_return, nc_scrap = L('loc_nc_stock'), L('loc_nc_return'), L('loc_nc_scrap')

# ---------- 1. 复核用户 ----------
reviewer = env['res.users'].search([('login', '=', 'cn_reviewer')], limit=1)
if not reviewer:
    reviewer = env['res.users'].create({'name': '仓库复核员 李工', 'login': 'cn_reviewer'})
print('REVIEWER', reviewer.name, reviewer.id)

# ---------- 2. 周期自动开单 ----------
step('周期自动开单（月/季/半年）')
env['cn.stock.count.plan']._cron_generate_due_plans()
for p in env['cn.stock.count.plan'].search([], order='id'):
    print('PLAN', p.name, p.count_type, p.date_start, '->', p.date_end,
          '| 盘点', p.counter_id.name, '| 复核', p.reviewer_id.name, '|', p.state)

# ---------- 3. 月度盘点：生成明细 + 同人校验 + 缺原因校验 ----------
step('月度盘点：生成明细')
plan = env['cn.stock.count.plan'].search([('count_type', '=', 'monthly')], limit=1)
if plan.counter_id == plan.reviewer_id:
    plan.reviewer_id = reviewer
plan.action_generate_lines()
print('明细行', len(plan.line_ids), '| 状态', plan.state)
for line in plan.line_ids:
    print('  LINE', line.location_id.complete_name, '|', line.product_id.display_name,
          '| 账面', line.theoretical_qty, '| 盘点', line.counted_qty, '| 复核', line.review_qty)

step('校验：盘点人=复核人 应被拦')
old_reviewer = plan.reviewer_id
plan.reviewer_id = plan.counter_id
guard(plan.action_submit_review, '同人盘点复核')
plan.reviewer_id = old_reviewer

step('录入实盘数（制造 2 个差异行）')
line_al = plan.line_ids.filtered(lambda l: l.product_id == al and l.location_id == rm_stock)[:1]
line_fa = plan.line_ids.filtered(lambda l: l.product_id == fa and l.location_id == fg_stock)[:1]
if line_al:
    line_al.counted_qty = line_al.theoretical_qty - 2.0
if line_fa:
    line_fa.counted_qty = line_fa.theoretical_qty - 1.0
print('差异行数', plan.diff_count, '| 差异金额', plan.diff_amount)

step('校验：有差异但未填原因 应被拦')
guard(plan.action_submit_review, '差异未填原因')
for line in plan.line_ids.filtered(lambda l: abs(l.diff_qty) > 0.0001):
    line.diff_reason = 'damaged' if line.product_id == al else 'lost'
plan.action_submit_review()
print('提交复核后状态', plan.state)

step('校验：复核数≠盘点数 应退回重盘')
guard(plan.action_approve, '复核数不一致')
print('状态', plan.state)

step('按盘点数复核并复核通过（落库存调整）')
for line in plan.line_ids.filtered(lambda l: abs(l.diff_qty) > 0.0001):
    line.review_qty = line.counted_qty
plan.action_submit_review()
plan.action_approve()
print('状态', plan.state, '| 复核时间', plan.review_date)
print('调整后 来料仓/来料入库 铝棒 =', qty(al, rm_stock), '| 成品仓/成品存放 FA-100 =', qty(fa, fg_stock))

# ---------- 4. 残次品转库 ----------
step('不良品转库：来料仓 → 不良品仓/待判定')
wiz = env['cn.quality.transfer.wizard'].create({
    'product_id': al.id, 'qty': 5.0,
    'src_location_id': rm_stock.id, 'dest_location_id': nc_stock.id,
    'reason': 'dimension', 'note': 'φ80 外径超差 0.15mm',
})
wiz.action_transfer()
print('NC/待判定 铝棒 =', qty(al, nc_stock), '| 来料入库 铝棒 =', qty(al, rm_stock))

step('待判定 → 退货待发（3kg 待退）')
wiz2 = env['cn.quality.transfer.wizard'].create({
    'product_id': al.id, 'qty': 3.0,
    'src_location_id': nc_stock.id, 'dest_location_id': nc_return.id,
    'reason': 'dimension', 'note': '供应商同意退货',
})
wiz2.action_transfer()
print('NC/退货待发 铝棒 =', qty(al, nc_return))

step('不合格品退回供应商')
vendor = env['res.partner'].search([('name', '=', '江苏铝业（演示供应商）')], limit=1)
if not vendor:
    vendor = env['res.partner'].create({
        'name': '江苏铝业（演示供应商）', 'supplier_rank': 1, 'is_company': True})
ret_wiz = env['cn.vendor.return.wizard'].create({
    'partner_id': vendor.id, 'product_id': al.id, 'qty': 3.0,
    'src_location_id': nc_return.id, 'reason': 'incoming',
    'origin': 'RM/IN/00004', 'note': '来料检不合格，整批退回',
})
ret_wiz.action_return()
print('退货单', ret_wiz.picking_id.name, ret_wiz.picking_id.state,
      '|', ret_wiz.picking_id.location_id.complete_name, '->',
      ret_wiz.picking_id.location_dest_id.complete_name)
print('NC/退货待发 铝棒 =', qty(al, nc_return))

# ---------- 5. 报废：审批前拦截 / 审批后放行 ----------
step('报废：待判定 2kg → 报废待批')
wiz3 = env['cn.quality.transfer.wizard'].create({
    'product_id': al.id, 'qty': 2.0,
    'src_location_id': nc_stock.id, 'dest_location_id': nc_scrap.id,
    'reason': 'material', 'note': '材质不符，判报废',
})
wiz3.action_transfer()
virtual = L('loc_scrap_virtual')
move = env['stock.move'].create({
    'name': '报废：铝棒 6061 φ80 2kg',
    'product_id': al.id,
    'product_uom_qty': 2.0,
    'location_id': nc_scrap.id,
    'location_dest_id': virtual.id,
    'is_scrap': True,
    'cn_scrap_reason': 'defective',
    'cn_scrap_note': '材质不符，已判不合格',
    'company_id': env.company.id,
})
move._action_confirm()
move._action_assign()
move.quantity = 2.0
guard(move._action_done, '未审批直接完工')
move.action_cn_scrap_approve()
move._action_done()
print('报废单', move.reference, move.state, '| 原因', move.cn_scrap_reason,
      '| 审批人', move.cn_scrap_approver_id.name, '| 成本', move.cn_scrap_cost)
print('NC/报废待批 铝棒 =', qty(al, nc_scrap), '| 报废销毁 铝棒 =', qty(al, virtual))

# ---------- 6. 汇总 ----------
step('结存汇总')
for label, prod, loc in (
        ('来料仓/来料入库', al, rm_stock),
        ('成品仓/成品存放', fa, fg_stock),
        ('不良品仓/待判定', al, nc_stock),
        ('不良品仓/退货待发', al, nc_return),
        ('不良品仓/报废待批', al, nc_scrap),
):
    print('%s | %s | %.2f' % (label, prod.display_name, qty(prod, loc)))

print('\n报废单总数(已完工):', env['stock.move'].search_count(
    [('is_scrap', '=', True), ('state', '=', 'done')]))
env.cr.commit()
print('COMMITTED')
