select
    po_id, product_id, supplier_id,
    cast(order_date as date)            as order_date,
    cast(expected_receipt_date as date) as expected_receipt_date,
    cast(ordered_qty as integer)        as ordered_qty,
    cast(received_qty as integer)       as received_qty,
    status
from {{ source('bronze', 'erp_purchase_orders') }}
