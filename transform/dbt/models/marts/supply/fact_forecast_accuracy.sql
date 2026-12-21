-- UC05. Rolling backtest: seasonal-naive vs actuals on history that has already happened,
-- so the forecast can be reported WITH its measured error instead of bare.
with weekly as (
    select category_english, date_trunc('week', purchase_date) as wk, sum(quantity) as units
    from {{ ref('fact_order_items') }}
    group by 1,2
),
compared as (
    select w.category_english, w.wk, w.units as actual_units, ly.units as forecast_units,
           w.units - ly.units as error_units
    from weekly w
    join weekly ly on ly.category_english = w.category_english
                  and ly.wk = w.wk - interval '52 weeks'
)
select
    category_english,
    'seasonal_naive_yoy_v1'                                        as model_version,
    count(*)                                                       as weeks_evaluated,
    round(avg(abs(error_units)), 2)                                as mae,
    round(avg(abs(error_units)) / nullif(avg(actual_units), 0), 4) as wape,
    round(avg(error_units), 2)                                     as bias,
    round(sqrt(avg(error_units * error_units)), 2)                 as rmse
from compared
group by 1
