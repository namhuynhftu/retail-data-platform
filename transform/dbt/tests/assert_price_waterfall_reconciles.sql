-- list_price * quantity - discount_amount must equal the realised revenue, or the
-- discount/margin story does not add up.
select order_id, order_item_id, list_price, quantity, discount_amount, net_unit_price
from {{ ref('fact_order_items') }}
where abs(list_price * quantity - discount_amount - net_unit_price * quantity) > 0.02
