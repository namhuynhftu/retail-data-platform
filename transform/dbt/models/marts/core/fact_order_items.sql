-- Line grain, now with the full price waterfall and an as-of cost.
--
-- Two corrections vs the old model:
--   1. net_item_revenue EXCLUDES freight (the old item_total included it, which inflated
--      revenue and made margin meaningless),
--   2. unit_cost is joined AS OF the order date from effective-dated ERP cost, instead of
--      applying one latest cost to five years of history.
select
    l.order_id,
    l.order_item_id,
    l.product_id,
    i.seller_id,
    l.category                                        as category_english,
    o.customer_unique_id,
    o.customer_state,
    o.order_status,
    l.order_date                                      as purchase_date,
    date_trunc('month', l.order_date)                 as purchase_month,
    l.quantity,
    l.list_price,
    l.net_unit_price,
    l.discount_amount,
    l.discount_pct,
    l.promo_id,
    l.freight_value,
    l.net_unit_price * l.quantity                     as net_item_revenue,
    l.net_unit_price * l.quantity + l.freight_value   as gross_item_revenue,
    c.unit_cost_brl                                   as unit_cost,
    l.quantity * c.unit_cost_brl                      as cogs,
    l.net_unit_price * l.quantity - l.quantity * c.unit_cost_brl as gross_margin
from {{ ref('stg_ecom_order_lines') }} l
join {{ ref('int_orders_base') }} o using (order_id)
left join {{ ref('stg_mysql_order_items') }} i
       on i.order_id = l.order_id and i.order_item_id = l.order_item_id
-- As-of cost join. Do NOT rely on the source's effective ranges being non-overlapping:
-- regenerating the ERP extract shifts period boundaries, and overlapping ranges silently
-- fanned this model out to 1,157,176 rows against 501,162 source lines (AOV 651 vs 340).
-- QUALIFY keeps exactly one cost per line — the most recent one in effect on the order date.
left join {{ ref('stg_erp_product_costs') }} c
       on c.product_id = l.product_id
      and l.order_date >= c.effective_from
qualify row_number() over (
    partition by l.order_id, l.order_item_id
    order by c.effective_from desc
) = 1
