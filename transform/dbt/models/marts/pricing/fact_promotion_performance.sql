-- UC12. Lift measured against the EXPLICIT control window declared in the source
-- (the 4 weeks preceding the promo, same category), not a random before/after comparison.
-- Incremental margin is net of the discount given away, so a "successful" promo that lost
-- money shows up as negative.
with treat as (
    select e.promo_id, e.target_category,
           sum(d.units_sold)     as units,
           sum(d.net_revenue)    as net_revenue,
           sum(d.gross_margin)   as gross_margin,
           sum(d.discount_amount) as discount_given,
           count(distinct d.purchase_date) as days
    from {{ ref('stg_pricing_promotion_exposures') }} e
    join {{ ref('fact_product_daily') }} d
      on d.category_english = e.target_category
     and d.purchase_date between e.window_start and e.window_end
    where e.arm = 'treatment'
    group by 1,2
),
ctrl as (
    select e.promo_id,
           sum(d.units_sold)   as units,
           sum(d.net_revenue)  as net_revenue,
           sum(d.gross_margin) as gross_margin,
           count(distinct d.purchase_date) as days
    from {{ ref('stg_pricing_promotion_exposures') }} e
    join {{ ref('fact_product_daily') }} d
      on d.category_english = e.target_category
     and d.purchase_date between e.window_start and e.window_end
    where e.arm = 'control'
    group by 1
)
select
    p.promo_id,
    p.target_category,
    p.mechanic,
    p.start_date,
    p.end_date,
    p.discount_pct,
    p.design_grade,
    t.days                                          as treatment_days,
    c.days                                          as control_days,
    t.units                                         as treatment_units,
    c.units                                         as control_units,
    -- Per-day rates make the two windows comparable even when their lengths differ.
    round(t.units * 1.0 / nullif(t.days, 0), 2)     as treatment_units_per_day,
    round(c.units * 1.0 / nullif(c.days, 0), 2)     as control_units_per_day,
    round(t.units * 1.0 / nullif(t.days, 0)
        - c.units * 1.0 / nullif(c.days, 0), 2)     as incremental_units_per_day,
    round((t.units * 1.0 / nullif(t.days, 0)) / nullif(c.units * 1.0 / nullif(c.days, 0), 0)
          - 1, 4)                                   as unit_lift_pct,
    round(t.net_revenue / nullif(t.days, 0) - c.net_revenue / nullif(c.days, 0), 2)
                                                    as incremental_revenue_per_day,
    round(t.gross_margin / nullif(t.days, 0) - c.gross_margin / nullif(c.days, 0), 2)
                                                    as incremental_margin_per_day,
    round(t.discount_given, 2)                      as discount_given,
    round((t.gross_margin / nullif(t.days, 0) - c.gross_margin / nullif(c.days, 0))
          * t.days, 2)                              as incremental_margin_total,
    (t.gross_margin / nullif(t.days, 0) - c.gross_margin / nullif(c.days, 0)) > 0
                                                    as is_margin_accretive,
    'lift_prepost_control_v1'                       as method_version
from {{ ref('stg_pricing_promotions') }} p
join treat t using (promo_id)
left join ctrl c using (promo_id)
