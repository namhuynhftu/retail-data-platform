with source as (
    select * from {{ source('bronze', 'mysql_order_items') }}
),

renamed as (
    select
        order_id,
        order_item_id,
        product_id,
        seller_id,
        cast(shipping_limit_date as timestamp) as shipping_limit_date,
        cast(price as decimal(10,2))           as price,
        cast(freight_value as decimal(10,2))   as freight_value,
        price + freight_value                  as item_total
    from source
)

select * from renamed
