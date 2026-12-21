select
    state,
    cast(cost_to_serve_brl as decimal(10,2))  as cost_to_serve_brl,
    cast(transit_days_from_hub as integer)    as transit_days_from_hub,
    cast(serviceable_coverage as double)      as serviceable_coverage,
    cast(has_hub as boolean)                  as has_hub
from {{ source('bronze', 'market_logistics_cost') }}
