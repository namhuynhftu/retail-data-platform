select
    sla_tier,
    cast(promised_ship_days as integer)   as promised_ship_days,
    cast(target_on_time_rate as double)   as target_on_time_rate,
    cast(max_cancel_rate as double)       as max_cancel_rate,
    cast(max_return_rate as double)       as max_return_rate,
    cast(effective_from as date)          as effective_from
from {{ source('bronze', 'config_seller_sla') }}
