-- The penetration DENOMINATOR. Without addressable_customers, UC11 can only rank growth.
select
    cast(month_start as date)                 as month_start,
    state,
    cast(population as bigint)                as population,
    cast(households as bigint)                as households,
    cast(addressable_customers as bigint)     as addressable_customers,
    cast(market_sales_brl as decimal(18,2))   as market_sales_brl,
    cast(competitor_density_index as double)  as competitor_density_index,
    cast(competitor_count as integer)         as competitor_count
from {{ source('bronze', 'market_geography_monthly') }}
