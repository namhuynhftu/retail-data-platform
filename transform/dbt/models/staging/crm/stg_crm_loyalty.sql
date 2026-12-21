select
    contact_id,
    customer_unique_id,
    tier,
    cast(points_earned as integer)   as points_earned,
    cast(points_redeemed as integer) as points_redeemed,
    membership_status
from {{ source('bronze', 'crm_loyalty') }}
