-- The identity map must be TALL: one row per (person, id type, id value). Cross-joining
-- order accounts against GA4 devices invented pairings that never co-occurred.
select customer_unique_id, id_type, id_value, count(*) as n
from {{ ref('bridge_customer_identity') }}
group by 1,2,3 having count(*) > 1
