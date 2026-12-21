select
    cast(event_date as date)                     as event_date,
    cast(event_timestamp as bigint)              as event_timestamp,
    user_pseudo_id,
    event_name,
    traffic_source,
    traffic_medium,
    device_category,
    geo_state,
    nullif(order_id, '')                         as order_id,
    cast(nullif(event_value_brl,'') as decimal(14,2)) as event_value_brl,
    nullif(product_id, '')                       as product_id,
    nullif(product_category, '')                 as product_category
from {{ source('bronze', 'ga4_events') }}
