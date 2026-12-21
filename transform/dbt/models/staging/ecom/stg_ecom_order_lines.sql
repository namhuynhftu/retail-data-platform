-- The price waterfall the operational DB never carried.
-- Invariant (tested in marts.yml): list_price * quantity - discount_amount = net_unit_price.
select
    order_id,
    cast(order_item_id as integer)          as order_item_id,
    product_id,
    category,
    cast(quantity as integer)               as quantity,
    cast(list_price as decimal(12,2))       as list_price,
    cast(net_unit_price as decimal(12,2))   as net_unit_price,
    cast(discount_amount as decimal(12,2))  as discount_amount,
    cast(discount_pct as double)            as discount_pct,
    nullif(promo_id, '')                    as promo_id,
    cast(freight_value as decimal(12,2))    as freight_value,
    cast(order_date as date)                as order_date
from {{ source('bronze', 'ecom_order_lines') }}
