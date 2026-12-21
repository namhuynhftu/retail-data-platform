select store_id, store_name, state, region, opened_date
from {{ ref('stg_wms_stores') }}
