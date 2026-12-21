select
    product_id,
    cast(effective_date as date)      as effective_date,
    cast(list_price as decimal(12,2)) as list_price,
    currency
from {{ source('bronze', 'ecom_price_list') }}
