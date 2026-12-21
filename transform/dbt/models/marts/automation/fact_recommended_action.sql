-- UC07. Ranked, evidence-linked actions. Each row names the domain, the evidence that
-- triggered it, and the value at stake — so the ranking is defensible and the agent is
-- reading recommendations, not inventing them.
with reorder as (
    select 'supply_chain' as domain, 'reorder_stock' as action_type,
           store_id || ' / ' || product_id as subject,
           'On hand ' || on_hand_qty || ' below reorder point '
             || round(reorder_point, 0) || '; lead time ' || round(lead_time_days, 0) || 'd'
             as evidence,
           recommended_order_qty * coalesce(avg_daily_units, 0) as value_at_stake,
           'high' as priority
    from {{ ref('fact_inventory_recommendation') }}
    where needs_reorder and recommended_order_qty > 0
),
winback as (
    select 'customer' as domain, recommended_action as action_type,
           customer_unique_id as subject,
           'Segment ' || rfm_segment || '; ' || recency_days || 'd since last order' as evidence,
           priority_value_brl as value_at_stake,
           case when rfm_segment = 'at_risk_high_value' then 'high' else 'medium' end as priority
    from {{ ref('fact_customer_target_list') }}
    where rfm_segment in ('at_risk_high_value', 'at_risk')
),
promo as (
    select 'pricing' as domain, 'stop_unprofitable_promo' as action_type,
           promo_id || ' (' || target_category || ')' as subject,
           'Incremental margin ' || round(incremental_margin_total, 0)
             || ' BRL against control window' as evidence,
           abs(incremental_margin_total) as value_at_stake,
           'high' as priority
    from {{ ref('fact_promotion_performance') }}
    where not is_margin_accretive and incremental_margin_total < 0
),
seller as (
    select 'marketplace' as domain, 'seller_sla_review' as action_type,
           seller_id as subject,
           'On-time ' || round(on_time_rate * 100, 1) || '% vs target '
             || round(target_on_time_rate * 100, 1) || '%' as evidence,
           net_revenue as value_at_stake,
           'medium' as priority
    from {{ ref('fact_seller_scorecard') }}
    where meets_on_time_sla is false and orders >= 10
),
geo as (
    select 'geography' as domain, 'increase_regional_spend' as action_type,
           state as subject,
           'Opportunity score ' || opportunity_score || '; penetration '
             || round(customer_penetration * 100, 3) || '%' as evidence,
           net_revenue_12m as value_at_stake,
           'medium' as priority
    from {{ ref('fact_geography_opportunity') }}
    where opportunity_score >= 50
),
unioned as (
    select * from reorder union all select * from winback union all select * from promo
    union all select * from seller union all select * from geo
)
select
    md5(domain || action_type || subject)      as action_id,
    (select max(purchase_date) from {{ ref('fact_orders') }}) as generated_at,
    domain, action_type, subject, evidence, priority,
    round(value_at_stake, 2)                   as value_at_stake,
    row_number() over (partition by domain order by value_at_stake desc) as rank_in_domain,
    'open'                                     as status,
    'action_rules_v1'                          as rule_version
from unioned
