-- UC08. ABC (revenue concentration) x XYZ (demand variability) classification — the
-- persisted assortment decision the old warehouse had no model for.
-- XYZ must measure demand variability across the WHOLE period, including weeks with no
-- sales. Taking stddev over only the days a product sold returns ~0 for every product
-- (most sell one unit on the days they sell at all) and collapses everything into class X.
with weekly as (
    select product_id, category_english, date_trunc('week', purchase_date) as wk,
           sum(units_sold) as units, sum(net_revenue) as net_revenue
    from {{ ref('fact_product_daily') }}
    group by 1,2,3
),
span as (
    select
        (select date_diff('week', min(purchase_date), max(purchase_date)) + 1
         from {{ ref('fact_product_daily') }}) as total_weeks
),
per_product as (
    select
        w.product_id, w.category_english,
        sum(w.net_revenue)                      as net_revenue,
        sum(w.units)                            as units_sold,
        count(*)                                as active_days,
        -- Zero-filled mean and variance: E[x] and E[x^2] are taken over EVERY week in the
        -- span, so weeks without sales pull the mean down and the variance up.
        sum(w.units) * 1.0 / max(sp.total_weeks)                      as unit_mean,
        sqrt(greatest(0,
             sum(w.units * w.units) * 1.0 / max(sp.total_weeks)
             - pow(sum(w.units) * 1.0 / max(sp.total_weeks), 2)))     as unit_sd
    from weekly w
    cross join span sp
    group by 1,2
),
ranked as (
    select *,
           sum(net_revenue) over (order by net_revenue desc)
             / nullif(sum(net_revenue) over (), 0) as cum_revenue_share,
           unit_sd / nullif(unit_mean, 0)          as cv,
           -- Absolute CV cut-offs (0.5 / 1.0) are meaningless on an intermittent catalogue:
           -- 33k SKUs each selling on ~15 days across 5 years put EVERY product in one
           -- class, whichever cut-off you pick. Tertiles of the observed CV distribution
           -- give a real three-way split that adapts to the assortment.
           ntile(3) over (order by unit_sd / nullif(unit_mean, 0)) as cv_tertile
    from per_product
)
select
    product_id,
    category_english,
    net_revenue,
    units_sold,
    active_days,
    round(cum_revenue_share, 4) as cum_revenue_share,
    round(coalesce(cv, 0), 3)   as demand_cv,
    case when cum_revenue_share <= 0.80 then 'A'
         when cum_revenue_share <= 0.95 then 'B' else 'C' end as abc_class,
    case cv_tertile when 1 then 'X' when 2 then 'Y' else 'Z' end as xyz_class,
    case when cum_revenue_share <= 0.80 and cv_tertile = 1 then 'core_protect'
         when cum_revenue_share <= 0.95                             then 'maintain'
         when units_sold <= 2                                       then 'delist_candidate'
         else 'tail_monitor' end                              as assortment_action
from ranked
