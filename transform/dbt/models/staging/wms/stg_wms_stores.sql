select
    store_id, store_name, state, region,
    cast(opened_date as date) as opened_date
from {{ source('bronze', 'wms_stores') }}
