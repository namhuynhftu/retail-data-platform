-- UC02: the order <-> campaign link, published in GOLD. Previously it sat in silver, so a
-- gold-only serving layer could never answer "which products did this campaign sell?".
-- attribution_weight sums to 1.0 per (order, model) — enforced by a test.
select
    a.order_id,
    a.campaign_id,
    a.attribution_model,
    a.attribution_weight,
    a.touch_date,
    a.state,
    c.campaign_name,
    c.channel,
    c.objective,
    o.net_revenue * a.attribution_weight as attributed_revenue,
    o.customer_unique_id,
    not o.is_repeat_customer             as is_new_customer
from {{ ref('stg_ads_attribution') }} a
join {{ ref('fact_orders') }} o using (order_id)
left join {{ ref('stg_ads_campaigns') }} c using (campaign_id)
