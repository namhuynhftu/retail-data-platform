-- One row per person. The original dimension had 199,997 rows for 129,699 people.
select customer_unique_id, count(*) as n
from {{ ref('dim_customer') }}
group by 1 having count(*) > 1
