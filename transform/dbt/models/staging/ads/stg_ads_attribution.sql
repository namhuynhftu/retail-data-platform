select
    attribution_id,
    order_id,
    campaign_id,
    attribution_model,
    cast(attribution_weight as double) as attribution_weight,
    cast(touch_date as date)           as touch_date,
    state
from {{ source('bronze', 'ads_attribution') }}
