select
    refund_id, return_id, order_id,
    cast(refund_amount_brl as decimal(12,2)) as refund_amount_brl,
    status, reason,
    cast(refund_date as date)                as refund_date
from {{ source('bronze', 'support_refunds') }}
