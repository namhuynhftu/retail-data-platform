select
    campaign_id,
    target_state,
    cast(planned_share as double) as planned_share
from {{ source('bronze', 'ads_campaign_targets') }}
