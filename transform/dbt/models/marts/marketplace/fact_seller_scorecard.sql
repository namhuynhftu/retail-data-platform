-- UC09. Weekly seller scorecard against the SLA tier's targets. The old dim_sellers had
-- revenue and order count only — no rating, delivery, on-time, cancel or return measure.
with base as (
    select
        i.seller_id,
        date_trunc('week', i.purchase_date)                       as week_start,
        count(distinct i.order_id)                                as orders,
        sum(i.net_item_revenue)                                   as net_revenue,
        avg(o.delivery_days)                                      as avg_delivery_days,
        avg(case when o.delivered_on_time then 1.0
                 when o.delivered_on_time is false then 0.0 end)  as on_time_rate,
        avg(o.csat_score)                                         as avg_csat,
        count(distinct case when o.order_status = 'canceled' then i.order_id end) * 1.0
            / nullif(count(distinct i.order_id), 0)               as cancel_rate,
        count(distinct case when o.has_refund then i.order_id end) * 1.0
            / nullif(count(distinct i.order_id), 0)               as return_rate
    from {{ ref('fact_order_items') }} i
    join {{ ref('fact_orders') }} o using (order_id)
    group by 1,2
)
select
    b.*,
    s.sla_tier,
    sla.target_on_time_rate,
    sla.max_cancel_rate,
    sla.max_return_rate,
    b.on_time_rate >= sla.target_on_time_rate      as meets_on_time_sla,
    b.cancel_rate  <= sla.max_cancel_rate          as meets_cancel_sla,
    b.return_rate  <= sla.max_return_rate          as meets_return_sla,
    -- Composite score: explicit, published weights so the ranking is arguable, not opaque.
    round(100 * (
        0.35 * least(1.0, coalesce(b.on_time_rate, 0))
      + 0.25 * least(1.0, coalesce(b.avg_csat, 0) / 5.0)
      + 0.20 * (1 - least(1.0, coalesce(b.return_rate, 0) / 0.2))
      + 0.20 * (1 - least(1.0, coalesce(b.cancel_rate, 0) / 0.1))
    ), 1) as seller_score
from base b
left join {{ ref('dim_seller') }} s using (seller_id)
left join {{ ref('stg_config_seller_sla') }} sla on sla.sla_tier = s.sla_tier
