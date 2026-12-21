-- Cross-system identity map, in TALL form: one row per (person, id type, id value).
--
-- The first version cross-joined order accounts against GA4 devices, which invents pairings
-- that never co-occurred — 663,300 rows for 130,205 people. A person legitimately has many
-- order account ids AND many device ids; pairing them arbitrarily is not identity
-- resolution, it is a cartesian product. Tall form states only what is actually known:
-- "this identifier belongs to this person".
with order_accounts as (
    select customer_unique_id, 'order_customer_id' as id_type, customer_id as id_value
    from {{ ref('stg_mysql_customers') }}
),
crm_contacts as (
    select customer_unique_id, 'crm_contact_id' as id_type, contact_id as id_value
    from {{ ref('stg_crm_contacts') }}
    where contact_id is not null
),
web_devices as (
    select customer_unique_id, 'ga4_user_pseudo_id' as id_type, user_pseudo_id as id_value
    from {{ ref('stg_ga4_user_map') }}
    where customer_unique_id is not null
)
select distinct customer_unique_id, id_type, id_value
from (
    select * from order_accounts
    union all select * from crm_contacts
    union all select * from web_devices
)
where id_value is not null
