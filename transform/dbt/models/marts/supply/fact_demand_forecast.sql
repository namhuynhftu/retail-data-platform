-- UC05. Transparent seasonal-naive baseline with an empirical interval, in SQL.
--
-- Deliberately NOT a black box: the plan's rule is to start with a baseline a planner can
-- audit and only escalate if a backtest justifies it. The forecast for a future date is
-- last year's same-week demand, scaled by the category's recent year-over-year trend.
-- Interval comes from the observed residual spread, not an assumption of normality.
with daily as (
    select category_english, purchase_date as d, sum(quantity) as units
    from {{ ref('fact_order_items') }}
    group by 1,2
),
weekly as (
    select category_english, date_trunc('week', d) as wk, sum(units) as units
    from daily group by 1,2
),
max_wk as (select max(wk) as last_wk from weekly),
trend as (
    -- YoY growth over the last 12 complete weeks vs the same weeks a year earlier.
    select w.category_english,
           sum(case when w.wk >  (select last_wk from max_wk) - interval '12 weeks'
                    then w.units end)                                        as recent,
           sum(case when w.wk <= (select last_wk from max_wk) - interval '52 weeks'
                    and  w.wk >  (select last_wk from max_wk) - interval '64 weeks'
                    then w.units end)                                        as year_ago
    from weekly w group by 1
),
resid as (
    -- Backtest residuals: how wrong seasonal-naive was historically, per category.
    select w.category_english,
           stddev_samp(w.units - ly.units)                        as resid_sd,
           avg(abs(w.units - ly.units))                           as mae,
           avg(abs(w.units - ly.units)) / nullif(avg(w.units), 0) as wape
    from weekly w
    join weekly ly on ly.category_english = w.category_english
                  and ly.wk = w.wk - interval '52 weeks'
    group by 1
),
horizon as (
    select (select last_wk from max_wk) + (interval '1 week' * h) as target_week, h
    from range(1, 13) t(h)
)
select
    w.category_english,
    cast(hz.target_week as date)                                            as target_week,
    hz.h                                                                    as horizon_weeks,
    cast((select last_wk from max_wk) as date)                              as training_cutoff_week,
    'seasonal_naive_yoy_v1'                                                 as model_version,
    round(w.units * coalesce(t.recent / nullif(t.year_ago, 0), 1.0), 1)     as forecast_units,
    round(greatest(0, w.units * coalesce(t.recent / nullif(t.year_ago, 0), 1.0)
          - 1.28 * coalesce(r.resid_sd, 0)), 1)                             as forecast_lower,
    round(w.units * coalesce(t.recent / nullif(t.year_ago, 0), 1.0)
          + 1.28 * coalesce(r.resid_sd, 0), 1)                              as forecast_upper,
    round(coalesce(t.recent / nullif(t.year_ago, 0), 1.0), 4)               as yoy_factor,
    round(coalesce(r.wape, 0), 4)                                           as backtest_wape
from horizon hz
join weekly w
  on w.wk = hz.target_week - interval '52 weeks'
left join trend t using (category_english)
left join resid r using (category_english)
