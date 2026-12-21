-- UC11. Monthly geography performance WITH the penetration denominator and regionally
-- allocated ad spend — the two things the old warehouse had no source for.
with orders as (
    select customer_state as state, date_trunc('month', purchase_date) as month_start,
           sum(net_revenue) as net_revenue, count(*) as orders,
           count(distinct customer_unique_id) as customers
    from {{ ref('fact_orders') }}
    group by 1,2
),
spend as (
    select state, date_trunc('month', spend_date) as month_start,
           sum(spend_brl) as ad_spend, sum(attributed_revenue) as attributed_revenue
    from {{ ref('fact_campaign_daily') }}
    group by 1,2
)
select
    m.state,
    m.month_start,
    m.population,
    m.addressable_customers,
    m.market_sales_brl,
    m.competitor_density_index,
    coalesce(o.net_revenue, 0)                                       as net_revenue,
    coalesce(o.orders, 0)                                            as orders,
    coalesce(o.customers, 0)                                         as customers,
    coalesce(s.ad_spend, 0)                                          as ad_spend,
    coalesce(s.attributed_revenue, 0)                                as attributed_revenue,
    -- Penetration: our customers as a share of the addressable base.
    coalesce(o.customers, 0) * 1.0 / nullif(m.addressable_customers, 0) as customer_penetration,
    -- Share of the regional market we actually captured.
    coalesce(o.net_revenue, 0) / nullif(m.market_sales_brl, 0)          as market_share,
    coalesce(s.ad_spend, 0) / nullif(o.net_revenue, 0)                  as spend_to_revenue_ratio,
    lg.cost_to_serve_brl,
    lg.serviceable_coverage
from {{ ref('stg_market_geography_monthly') }} m
left join orders o using (state, month_start)
left join spend  s using (state, month_start)
left join {{ ref('stg_market_logistics_cost') }} lg using (state)
