-- design_grade records whether the promo window was placed on a genuinely high-demand
-- week ('effective') or an ordinary one ('standard'). Lift analysis should find a real
-- difference between the two — that is the check that the promo model works.
select
    promo_id,
    target_category,
    mechanic,
    cast(start_date as date)          as start_date,
    cast(end_date as date)            as end_date,
    cast(duration_days as integer)    as duration_days,
    cast(discount_pct as double)      as discount_pct,
    cast(budget_brl as decimal(14,2)) as budget_brl,
    design_grade
from {{ source('bronze', 'pricing_promotions') }}
