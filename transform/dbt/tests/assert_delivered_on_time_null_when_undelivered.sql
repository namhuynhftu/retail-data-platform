-- "Not delivered yet" is not the same statement as "arrived late". Flagging undelivered
-- orders false made every naive on-time metric wrong.
select order_id, order_status, delivered_on_time
from {{ ref('fact_orders') }}
where order_status <> 'delivered' and delivered_on_time is not null
