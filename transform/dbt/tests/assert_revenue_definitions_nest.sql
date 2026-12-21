-- GMV >= booked >= net must hold: cancellations and refunds only ever subtract.
select order_id, gross_merchandise_value, booked_revenue, net_revenue
from {{ ref('fact_orders') }}
where gross_merchandise_value < booked_revenue - 0.01
   or booked_revenue < net_revenue - 0.01
