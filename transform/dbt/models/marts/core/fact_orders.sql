-- Order grain. Revenue is stated three ways on purpose, because "revenue" alone was the
-- single most-disputed number in the old warehouse:
--   gross_merchandise_value — item revenue excl. freight, ALL statuses
--   booked_revenue          — GMV excluding cancelled/unavailable
--   net_revenue             — booked, less refunds  (the number finance recognises)
with lines as (
    select order_id,
           sum(net_item_revenue) as items_net_revenue,
           sum(freight_value)    as total_freight,
           sum(cogs)             as total_cogs,
           count(*)              as item_count
    from {{ ref('fact_order_items') }}
    group by 1
),
refunds as (
    select order_id, sum(refund_amount_brl) as refund_amount
    from {{ ref('stg_support_refunds') }}
    group by 1
)
select
    o.order_id,
    o.customer_id,
    o.customer_unique_id,
    o.customer_city,
    o.customer_state,
    o.order_status,
    o.purchased_at,
    o.purchase_date,
    date_trunc('month', o.purchase_date) as purchase_month,
    o.approved_at,
    o.shipped_at,
    o.delivered_at,
    o.estimated_delivery_at,
    coalesce(l.item_count, 0)            as item_count,
    coalesce(l.items_net_revenue, 0)     as gross_merchandise_value,
    coalesce(l.total_freight, 0)         as total_freight,
    coalesce(l.total_cogs, 0)            as total_cogs,
    case when o.order_status in ('canceled', 'unavailable') then 0
         else coalesce(l.items_net_revenue, 0) end                       as booked_revenue,
    case when o.order_status in ('canceled', 'unavailable') then 0
         else coalesce(l.items_net_revenue, 0) - coalesce(r.refund_amount, 0)
    end                                                                  as net_revenue,
    coalesce(r.refund_amount, 0)         as refund_amount,
    r.refund_amount is not null          as has_refund,
    s.days_late,
    -- NULL, never false, when the order was not delivered: "not delivered" is not "late".
    s.is_late                            as delivered_late,
    case when o.delivered_at is not null then not coalesce(s.is_late, false) end
                                         as delivered_on_time,
    o.delivery_days,
    cs.csat_score,
    o.is_repeat_customer
from {{ ref('int_orders_base') }} o
left join lines l   using (order_id)
left join refunds r using (order_id)
left join {{ ref('stg_wms_shipments') }} s using (order_id)
left join {{ ref('stg_support_csat') }} cs using (order_id)
