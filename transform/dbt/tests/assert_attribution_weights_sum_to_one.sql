-- Attribution weights must sum to exactly 1.0 per order, or attributed revenue is
-- double-counted and ROAS is overstated.
select order_id, sum(attribution_weight) as total_weight
from {{ ref('bridge_order_campaign') }}
group by 1
having abs(sum(attribution_weight) - 1.0) > 0.001
