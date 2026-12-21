-- Order spine shared by fact_orders and fact_order_items, so both agree on customer
-- identity, dates and the repeat flag without either depending on the other.
with per_person as (
    select c.customer_unique_id, count(*) as person_orders
    from {{ ref('stg_mysql_orders') }} o
    join {{ ref('stg_mysql_customers') }} c using (customer_id)
    group by 1
)
select
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    c.city  as customer_city,
    c.state as customer_state,
    o.order_status,
    o.purchased_at,
    cast(o.purchased_at as date)                     as purchase_date,
    o.approved_at,
    o.shipped_at,
    o.delivered_at,
    o.estimated_delivery_at,
    date_diff('day', o.purchased_at, o.delivered_at)
                                                     as delivery_days,
    p.person_orders >= 2                             as is_repeat_customer
from {{ ref('stg_mysql_orders') }} o
join {{ ref('stg_mysql_customers') }} c using (customer_id)
left join per_person p on p.customer_unique_id = c.customer_unique_id
