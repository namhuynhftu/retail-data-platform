-- Treatment/control windows. The control arm is the 4 weeks immediately preceding the
-- promo in the same category — an explicit, testable counterfactual.
select
    promo_id, target_category, arm,
    cast(window_start as date) as window_start,
    cast(window_end as date)   as window_end
from {{ source('bronze', 'pricing_promotion_exposures') }}
