select
    r.refund_id, r.return_id, r.order_id, r.refund_date,
    r.refund_amount_brl, r.reason, r.status,
    ret.product_id, ret.quantity, ret.requested_date, ret.received_date,
    o.customer_state, o.customer_unique_id
from {{ ref('stg_support_refunds') }} r
left join {{ ref('stg_support_returns') }} ret using (return_id)
left join {{ ref('int_orders_base') }} o on o.order_id = r.order_id
