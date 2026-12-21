select
    ticket_id, order_id, topic, channel,
    cast(opened_date as date)             as opened_date,
    cast(nullif(closed_date,'') as date)  as closed_date,
    status,
    cast(first_response_hours as double)  as first_response_hours
from {{ source('bronze', 'support_tickets') }}
