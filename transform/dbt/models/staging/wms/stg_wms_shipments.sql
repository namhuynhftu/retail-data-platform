-- Shipment lifecycle. days_late is signed: positive = late, negative = early.
-- is_late is NULL when the parcel has not been delivered — never false, because
-- "not delivered yet" is not the same statement as "arrived late".
select
    shipment_id,
    order_id,
    carrier_id,
    destination_state,
    cast(order_ts as timestamp)                      as order_ts,
    cast(nullif(shipped_ts, '') as timestamp)        as shipped_ts,
    cast(nullif(promised_ts, '') as timestamp)       as promised_ts,
    cast(nullif(delivered_ts, '') as timestamp)      as delivered_ts,
    cast(nullif(days_late, '') as double)            as days_late,
    cast(nullif(is_late, '') as boolean)             as is_late,
    status,
    nullif(delay_code, '')                           as delay_code
from {{ source('bronze', 'wms_shipments') }}
