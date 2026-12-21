-- UC11 prescriptive output. Every weight is published, so the ranking can be argued with
-- rather than taken on faith. Score rises with unmet demand and falls with cost/competition.
with customers_12m as (
    -- Distinct PEOPLE over the trailing year. Summing monthly customer counts would
    -- double-count anyone who bought in more than one month.
    select customer_state as state, count(distinct customer_unique_id) as customers_12m
    from {{ ref('fact_orders') }}
    where purchase_date >= (select max(purchase_date) - interval '12 months'
                            from {{ ref('fact_orders') }})
    group by 1
),
recent as (
    select state,
           sum(net_revenue)          as net_revenue_12m,
           sum(ad_spend)             as ad_spend_12m,
           max(market_share)         as market_share,
           max(competitor_density_index) as competitor_density,
           max(addressable_customers)    as addressable_customers,
           max(cost_to_serve_brl)        as cost_to_serve,
           max(serviceable_coverage)     as serviceable_coverage,
           max(addressable_customers)    as addressable_denom
    from {{ ref('fact_geography_performance') }}
    where month_start >= (select max(month_start) - interval '12 months'
                          from {{ ref('fact_geography_performance') }})
    group by 1
),
recent_pen as (
    select r.*, coalesce(c.customers_12m, 0) as customers_12m,
           coalesce(c.customers_12m, 0) * 1.0 / nullif(r.addressable_denom, 0) as penetration
    from recent r left join customers_12m c using (state)
),
normed as (
    select *,
        net_revenue_12m / nullif(max(net_revenue_12m) over (), 0)         as revenue_idx,
        1 - penetration / nullif(max(penetration) over (), 0)             as headroom_idx,
        1 - (ad_spend_12m / nullif(net_revenue_12m, 0))
            / nullif(max(ad_spend_12m / nullif(net_revenue_12m, 0)) over (), 0)
                                                                          as underspend_idx,
        1 - competitor_density / nullif(max(competitor_density) over (), 0) as competition_idx,
        1 - cost_to_serve / nullif(max(cost_to_serve) over (), 0)         as cost_idx
    from recent_pen
)
select
    state, net_revenue_12m, ad_spend_12m, addressable_customers, customers_12m,
    round(penetration, 5)        as customer_penetration,
    round(market_share, 5)       as market_share,
    competitor_density, cost_to_serve, serviceable_coverage,
    round(coalesce(revenue_idx, 0), 4)      as revenue_idx,
    round(coalesce(headroom_idx, 0), 4)     as headroom_idx,
    round(coalesce(underspend_idx, 0), 4)   as underspend_idx,
    round(coalesce(competition_idx, 0), 4)  as competition_idx,
    round(coalesce(cost_idx, 0), 4)         as cost_idx,
    -- Published weights: demand 30 / headroom 25 / underspend 20 / competition 15 / cost 10.
    round(100 * (0.30 * coalesce(revenue_idx, 0)
               + 0.25 * coalesce(headroom_idx, 0)
               + 0.20 * coalesce(underspend_idx, 0)
               + 0.15 * coalesce(competition_idx, 0)
               + 0.10 * coalesce(cost_idx, 0)), 1) as opportunity_score,
    'opportunity_weights_v1' as scoring_version
from normed
