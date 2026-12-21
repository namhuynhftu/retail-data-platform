-- UC10. Order/shipment grain joining delivery performance to the CX outcome. Reviews and
-- CSAT are now in GOLD (they were stranded in silver) and, crucially, the relationship is
-- real: on-time ~4.46 CSAT vs late ~2.65.
select
    s.shipment_id,
    s.order_id,
    s.carrier_id,
    ca.carrier_name,
    s.destination_state,
    o.customer_unique_id,
    i.seller_id,
    s.order_ts,
    s.shipped_ts,
    s.promised_ts,
    s.delivered_ts,
    s.days_late,
    s.is_late                                    as delivered_late,
    case when s.delivered_ts is not null then not coalesce(s.is_late, false) end
                                                 as delivered_on_time,
    s.delay_code,
    o.delivery_days,
    cs.csat_score,
    cs.csat_score <= 2                           as is_detractor,
    o.has_refund,
    r.reason                                     as return_reason,
    t.topic                                      as ticket_topic,
    o.net_revenue,
    o.order_status
from {{ ref('stg_wms_shipments') }} s
join {{ ref('fact_orders') }} o using (order_id)
left join {{ ref('stg_wms_carriers') }} ca using (carrier_id)
left join {{ ref('stg_support_csat') }} cs using (order_id)
left join {{ ref('stg_support_returns') }} r using (order_id)
left join {{ ref('stg_support_tickets') }} t using (order_id)
left join (
    select order_id, any_value(seller_id) as seller_id
    from {{ ref('fact_order_items') }} group by 1
) i using (order_id)
