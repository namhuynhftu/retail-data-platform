select
    store_id, abc_class,
    cast(service_level as double)          as service_level,
    safety_stock_method,
    cast(review_cadence_days as integer)   as review_cadence_days,
    cast(target_days_cover as integer)     as target_days_cover,
    cast(effective_from as date)           as effective_from
from {{ source('bronze', 'config_inventory_policy') }}
