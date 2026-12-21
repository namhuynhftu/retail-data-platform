-- UC03. Person-grain RFM with named segments. Scores are quintiles within the population,
-- computed as of the warehouse max date so the snapshot is reproducible.
with base as (
    select
        customer_unique_id, state, total_orders, delivered_orders,
        lifetime_net_revenue, first_order_at, last_order_at, recency_days,
        loyalty_tier, lifecycle_stage
    from {{ ref('dim_customer') }}
),
scored as (
    select *,
        6 - ntile(5) over (order by recency_days desc)          as recency_score,
        ntile(5) over (order by total_orders)                   as frequency_score,
        ntile(5) over (order by lifetime_net_revenue)            as monetary_score
    from base
)
select
    *,
    -- The snapshot date this RFM was computed as of; also the semantic layer's time grain.
    (select max(purchase_date) from {{ ref('fact_orders') }}) as snapshot_date,
    recency_score + frequency_score + monetary_score as rfm_total,
    case
        when recency_score >= 4 and frequency_score >= 4 and monetary_score >= 4 then 'champions'
        when recency_score >= 4 and frequency_score >= 3                        then 'loyal'
        when recency_score >= 4 and frequency_score <= 2                        then 'new_or_promising'
        when recency_score = 3                                                  then 'needs_attention'
        when recency_score <= 2 and monetary_score >= 4                         then 'at_risk_high_value'
        when recency_score <= 2 and frequency_score >= 3                        then 'at_risk'
        else 'hibernating'
    end as rfm_segment,
    -- Churn label: no purchase in 2x the population's median inter-purchase gap.
    recency_days > 270 and total_orders >= 2 as is_churned
from scored
