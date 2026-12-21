select
    contact_id,
    customer_unique_id,
    cast(email_opt_in as boolean)     as email_opt_in,
    cast(sms_opt_in as boolean)       as sms_opt_in,
    cast(profiling_opt_in as boolean) as profiling_opt_in,
    cast(consent_date as date)        as consent_date
from {{ source('bronze', 'crm_consent') }}
