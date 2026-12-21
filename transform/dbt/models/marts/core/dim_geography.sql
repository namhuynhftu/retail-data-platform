-- Conformed geography with the market denominator attached, so penetration is computable.
with latest_market as (
    select state, addressable_customers, population, households,
           market_sales_brl, competitor_density_index, competitor_count,
           row_number() over (partition by state order by month_start desc) as rn
    from {{ ref('stg_market_geography_monthly') }}
)
select
    m.state,
    m.population,
    m.households,
    m.addressable_customers,
    m.market_sales_brl              as latest_month_market_sales_brl,
    m.competitor_density_index,
    m.competitor_count,
    l.cost_to_serve_brl,
    l.transit_days_from_hub,
    l.serviceable_coverage,
    l.has_hub
from latest_market m
left join {{ ref('stg_market_logistics_cost') }} l using (state)
where m.rn = 1
