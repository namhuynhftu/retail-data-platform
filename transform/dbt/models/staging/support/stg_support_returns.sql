select
    return_id, order_id, nullif(product_id, '') as product_id, reason,
    cast(quantity as integer)                   as quantity,
    cast(requested_date as date)                as requested_date,
    cast(received_date as date)                 as received_date,
    cast(refund_amount_brl as decimal(12,2))    as refund_amount_brl,
    status
from {{ source('bronze', 'support_returns') }}
