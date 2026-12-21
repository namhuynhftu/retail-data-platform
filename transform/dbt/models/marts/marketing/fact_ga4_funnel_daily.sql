-- UC02/UC03: the web funnel. Conversion rate needs a denominator, which only GA4 has —
-- orders alone cannot tell you how many people looked and did not buy.
select
    event_date,
    geo_state                                                        as state,
    traffic_source,
    traffic_medium,
    device_category,
    count(distinct case when event_name = 'session_start'  then user_pseudo_id end) as sessions,
    count(distinct case when event_name = 'view_item'      then user_pseudo_id end) as viewers,
    count(distinct case when event_name = 'add_to_cart'    then user_pseudo_id end) as adders,
    count(distinct case when event_name = 'begin_checkout' then user_pseudo_id end) as checkouts,
    count(distinct case when event_name = 'purchase'       then order_id end)       as purchases,
    sum(case when event_name = 'purchase' then event_value_brl else 0 end)          as purchase_value_brl,
    count(distinct case when event_name = 'purchase' then order_id end) * 1.0
        / nullif(count(distinct case when event_name = 'session_start' then user_pseudo_id end), 0)
                                                                                     as conversion_rate
from {{ ref('stg_ga4_events') }}
group by 1,2,3,4,5
