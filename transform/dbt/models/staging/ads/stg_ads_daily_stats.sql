-- Daily ad spend at campaign x state grain. `spend_date` is a genuine business date:
-- the lake partition is `ingested_on=`, so Hive inference can no longer overwrite it.
select
    spend_id,
    campaign_id,
    channel,
    product_category,
    state,
    cast(spend_date as date)          as spend_date,
    cast(spend_brl as decimal(14,2))  as spend_brl,
    cast(impressions as bigint)       as impressions,
    cast(clicks as bigint)            as clicks,
    cast(conversions as bigint)       as conversions
from {{ source('bronze', 'ads_daily_stats') }}
