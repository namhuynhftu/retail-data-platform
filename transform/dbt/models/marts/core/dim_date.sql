-- Time spine for the semantic layer. MetricFlow needs a dense, gap-free date series to
-- resolve metric_time and cumulative metrics correctly.
with bounds as (
    select min(purchase_date) as d0, max(purchase_date) as d1 from {{ ref('fact_orders') }}
)
select
    cast(d as date)                       as date_day,
    year(d)                               as year,
    quarter(d)                            as quarter,
    month(d)                              as month,
    day(d)                                as day,
    dayofweek(d)                          as day_of_week,
    dayname(d)                            as day_name,
    monthname(d)                          as month_name,
    date_trunc('week', d)                 as week_start,
    date_trunc('month', d)                as month_start,
    date_trunc('quarter', d)              as quarter_start,
    date_trunc('year', d)                 as year_start,
    dayofweek(d) in (0, 6)                as is_weekend,
    strftime(d, '%Y-%m')                  as year_month
from bounds, unnest(generate_series(d0, d1, interval '1 day')) t(d)
