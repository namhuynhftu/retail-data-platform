-- A recommendation that violates MOQ or case pack cannot actually be placed.
select store_id, product_id, recommended_order_qty, min_order_qty, case_pack_qty
from {{ ref('fact_inventory_recommendation') }}
where recommended_order_qty > 0
  and (recommended_order_qty < min_order_qty
       or mod(recommended_order_qty, case_pack_qty) <> 0)
