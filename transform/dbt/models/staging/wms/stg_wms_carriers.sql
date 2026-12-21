select
    carrier_id, carrier_name,
    cast(base_on_time_rate as double) as base_on_time_rate,
    cast(promised_days as integer)    as promised_days
from {{ source('bronze', 'wms_carriers') }}
