-- The GA4 pseudo-id <-> person link. Identity resolution across web and orders lives here.
select user_pseudo_id, customer_unique_id
from {{ source('bronze', 'ga4_user_map') }}
