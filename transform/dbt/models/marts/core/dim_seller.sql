-- SLA tier is assigned by REVENUE PERCENTILE, not an absolute order count. Absolute
-- thresholds are brittle: on this marketplace every seller has 121-208 orders, so a
-- >=500 / >=100 rule put all 3,095 sellers in one tier and the SLA comparison was vacuous.
-- Percentiles adapt to whatever distribution the business actually has.
with vol as (
    select seller_id,
           count(distinct order_id) as orders,
           sum(net_item_revenue)    as net_revenue
    from {{ ref('fact_order_items') }}
    group by 1
),
tiered as (
    select seller_id, orders, net_revenue,
           ntile(10) over (order by net_revenue) as revenue_decile
    from vol
)
select
    s.seller_id,
    s.city   as seller_city,
    s.state  as seller_state,
    coalesce(t.orders, 0)      as total_orders,
    coalesce(t.net_revenue, 0) as total_net_revenue,
    case when t.revenue_decile >= 9 then 'premium'      -- top 20%
         when t.revenue_decile >= 4 then 'standard'     -- middle 50%
         else 'basic' end      as sla_tier
from {{ ref('stg_mysql_sellers') }} s
left join tiered t using (seller_id)
