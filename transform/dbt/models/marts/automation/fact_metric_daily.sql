-- UC06/UC07. One long table of every monitored business metric by day. Anomaly detection
-- and the weekly review both read this, so an alert and the report can never disagree
-- about what a metric was on a given day.
with orders as (
    select purchase_date as metric_date,
           sum(net_revenue)                                            as net_revenue,
           count(*)                                                    as order_count,
           avg(net_revenue)                                            as aov,
           count(*) filter (where order_status = 'canceled') * 1.0 / count(*) as cancel_rate,
           count(*) filter (where has_refund) * 1.0 / count(*)         as return_rate,
           avg(case when delivered_on_time then 1.0
                    when delivered_on_time is false then 0.0 end)      as on_time_rate,
           avg(csat_score)                                             as avg_csat
    from {{ ref('fact_orders') }}
    group by 1
),
spend as (
    select spend_date as metric_date, sum(spend_brl) as ad_spend,
           sum(attributed_revenue) / nullif(sum(spend_brl), 0) as roas
    from {{ ref('fact_campaign_daily') }}
    group by 1
),
margin as (
    select purchase_date as metric_date,
           sum(gross_margin) / nullif(sum(net_revenue), 0) as gross_margin_pct
    from {{ ref('fact_product_daily') }}
    group by 1
),
unioned as (
    select metric_date, 'net_revenue'      as metric_name, net_revenue      as metric_value from orders
    union all select metric_date, 'order_count',      order_count      from orders
    union all select metric_date, 'aov',              aov              from orders
    union all select metric_date, 'cancel_rate',      cancel_rate      from orders
    union all select metric_date, 'return_rate',      return_rate      from orders
    union all select metric_date, 'on_time_rate',     on_time_rate     from orders
    union all select metric_date, 'avg_csat',         avg_csat         from orders
    union all select metric_date, 'ad_spend',         ad_spend         from spend
    union all select metric_date, 'roas',             roas             from spend
    union all select metric_date, 'gross_margin_pct', gross_margin_pct from margin
)
select
    metric_date,
    metric_name,
    metric_value,
    -- 28-day trailing baseline, EXCLUDING the current day so a spike cannot mask itself.
    avg(metric_value) over (partition by metric_name order by metric_date
                            rows between 28 preceding and 1 preceding) as baseline_28d,
    stddev_samp(metric_value) over (partition by metric_name order by metric_date
                            rows between 28 preceding and 1 preceding) as stddev_28d
from unioned
where metric_value is not null
