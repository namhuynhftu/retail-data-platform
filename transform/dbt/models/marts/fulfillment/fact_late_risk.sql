-- UC10 predictive output, scoped to shipments that are ACTUALLY IN FLIGHT as of the
-- warehouse date. The old warehouse called 9,971 already-overdue stale orders a
-- "prediction set"; scoring the past is not forecasting.
--
-- Transparent additive risk model (rule_version pinned), built from measured drivers:
-- carrier base on-time rate, destination transit distance, and how much of the promised
-- window has already elapsed.
with as_of as (select max(purchase_date) as d from {{ ref('fact_orders') }}),
in_flight as (
    select s.*, o.net_revenue, o.customer_state
    from {{ ref('stg_wms_shipments') }} s
    join {{ ref('fact_orders') }} o using (order_id)
    where s.delivered_ts is null
      and o.order_status in ('shipped', 'processing', 'invoiced', 'approved', 'created')
      and s.promised_ts >= (select d from as_of)   -- still has a future promise to keep
),
scored as (
    select
        f.shipment_id, f.order_id, f.carrier_id, f.destination_state,
        f.order_ts, f.shipped_ts, f.promised_ts, f.net_revenue,
        (select d from as_of)                                     as score_date,
        coalesce(c.base_on_time_rate, 0.85)                       as carrier_on_time_rate,
        coalesce(lg.transit_days_from_hub, 4)                     as transit_days,
        date_diff('day', (select d from as_of), cast(f.promised_ts as date)) as days_to_promise,
        f.shipped_ts is null                                      as not_yet_shipped
    from in_flight f
    left join {{ ref('stg_wms_carriers') }} c using (carrier_id)
    left join {{ ref('stg_market_logistics_cost') }} lg on lg.state = f.destination_state
)
select
    *,
    'late_risk_rules_v1' as rule_version,
    least(0.99, greatest(0.01,
          (1 - carrier_on_time_rate)                                  -- carrier baseline
        + case when not_yet_shipped then 0.25 else 0 end              -- not picked up yet
        + greatest(0, (transit_days - days_to_promise)) * 0.08        -- not enough runway
    )) as late_risk_score,
    case when least(0.99, greatest(0.01,
          (1 - carrier_on_time_rate)
        + case when not_yet_shipped then 0.25 else 0 end
        + greatest(0, (transit_days - days_to_promise)) * 0.08)) >= 0.5 then 'high'
         when least(0.99, greatest(0.01,
          (1 - carrier_on_time_rate)
        + case when not_yet_shipped then 0.25 else 0 end
        + greatest(0, (transit_days - days_to_promise)) * 0.08)) >= 0.25 then 'medium'
         else 'low' end as risk_band
from scored
