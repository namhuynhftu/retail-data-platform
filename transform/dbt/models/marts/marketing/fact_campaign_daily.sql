-- UC02. Campaign x date x state grain — the model the old lifetime-only campaign fact
-- could not provide. ROAS here is attributed_revenue / spend at a matched grain; the old
-- metric divided ALL company revenue by ad spend and returned 23.98 instead of ~10.8.
with spend as (
    select campaign_id, spend_date, state, channel, product_category,
           sum(spend_brl) as spend_brl, sum(impressions) as impressions,
           sum(clicks) as clicks, sum(conversions) as conversions
    from {{ ref('stg_ads_daily_stats') }}
    group by 1,2,3,4,5
),
attributed as (
    select a.campaign_id, a.touch_date as spend_date, a.state,
           count(distinct a.order_id)                       as attributed_orders,
           sum(o.net_revenue * a.attribution_weight)        as attributed_revenue,
           count(distinct case when not o.is_repeat_customer then o.customer_unique_id end)
                                                            as new_customers
    from {{ ref('stg_ads_attribution') }} a
    join {{ ref('fact_orders') }} o using (order_id)
    group by 1,2,3
)
select
    s.campaign_id,
    c.campaign_name,
    c.objective,
    s.channel,
    s.product_category,
    s.state,
    s.spend_date,
    s.spend_brl,
    s.impressions,
    s.clicks,
    s.conversions,
    coalesce(a.attributed_orders, 0)                        as attributed_orders,
    coalesce(a.attributed_revenue, 0)                       as attributed_revenue,
    coalesce(a.new_customers, 0)                            as new_customers,
    s.clicks * 1.0 / nullif(s.impressions, 0)               as ctr,
    s.spend_brl / nullif(s.clicks, 0)                       as cost_per_click,
    s.spend_brl / nullif(s.conversions, 0)                  as cost_per_conversion,
    coalesce(a.attributed_revenue, 0) / nullif(s.spend_brl, 0) as roas
from spend s
left join attributed a
       on a.campaign_id = s.campaign_id and a.spend_date = s.spend_date and a.state = s.state
left join {{ ref('stg_ads_campaigns') }} c on c.campaign_id = s.campaign_id
