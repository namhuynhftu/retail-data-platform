-- Person-grain CRM identity. This is the source of the person key the whole customer
-- domain hangs off: customer_unique_id, not the per-order customer_id.
select
    contact_id,
    customer_unique_id,
    state,
    city,
    zip_code_prefix,
    lifecycle_stage,
    acquisition_source,
    cast(first_seen_date as date)   as first_seen_date,
    cast(last_seen_date as date)    as last_seen_date,
    cast(orders_to_date as integer) as orders_to_date,
    cast(value_to_date as decimal(14,2)) as value_to_date,
    loyalty_tier,
    cast(created_date as date)      as created_date
from {{ source('bronze', 'crm_contacts') }}
