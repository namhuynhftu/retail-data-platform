-- UC04 prescriptive output. Reorder quantity obeys MOQ and case pack, and safety stock is
-- computed from the SERVICE LEVEL in config x lead-time variability from ERP — not a
-- hard-coded 7-day rule like the old model.
with latest as (
    select *, row_number() over (partition by store_id, product_id
                                 order by snapshot_date desc) as rn
    from {{ ref('fact_inventory_snapshot') }}
),
abc as (
    -- ABC by revenue contribution, so the service level applied is class-appropriate.
    select product_id,
           case when pct <= 0.8 then 'A' when pct <= 0.95 then 'B' else 'C' end as abc_class
    from (
        select product_id,
               sum(sum(net_item_revenue)) over (order by sum(net_item_revenue) desc)
                 / nullif(sum(sum(net_item_revenue)) over (), 0) as pct
        from {{ ref('fact_order_items') }} group by 1
    )
),
joined as (
    select
        l.store_id, l.product_id, l.snapshot_date, l.on_hand_qty, l.avg_daily_units,
        l.days_of_cover,
        coalesce(a.abc_class, 'C')                       as abc_class,
        coalesce(p.lead_time_days_mean, 14)              as lead_time_days,
        coalesce(p.lead_time_days_stddev, 3)             as lead_time_stddev,
        coalesce(p.min_order_qty, 1)                     as min_order_qty,
        coalesce(p.case_pack_qty, 1)                     as case_pack_qty,
        coalesce(pol.service_level, 0.95)                as service_level,
        coalesce(pol.target_days_cover, 14)              as target_days_cover
    from latest l
    left join abc a using (product_id)
    left join {{ ref('dim_product') }} p using (product_id)
    left join {{ ref('stg_config_inventory_policy') }} pol
           on pol.store_id = l.store_id and pol.abc_class = coalesce(a.abc_class, 'C')
    where l.rn = 1
),
sized as (
    select *,
        -- z for the service level (normal approximation), then the textbook safety stock.
        case when service_level >= 0.99 then 2.33 when service_level >= 0.98 then 2.05
             when service_level >= 0.95 then 1.65 when service_level >= 0.90 then 1.28
             else 1.04 end                                                as z_score,
        avg_daily_units * lead_time_days                                  as lead_time_demand
    from joined
),
policy as (
    select *,
        z_score * lead_time_stddev * avg_daily_units                      as safety_stock,
        lead_time_demand + z_score * lead_time_stddev * avg_daily_units   as reorder_point
    from sized
)
select
    *,
    greatest(0, avg_daily_units * target_days_cover + safety_stock - on_hand_qty)
        as raw_reorder_qty,
    -- Apply the supplier minimum FIRST, then round the result up to a whole case pack.
    -- Doing it the other way round (greatest(moq, rounded)) returns the raw MOQ whenever the
    -- MOQ is the larger value, and an MOQ of 50 against a case pack of 6 is not orderable.
    case when greatest(0, avg_daily_units * target_days_cover + safety_stock - on_hand_qty) <= 0
         then 0
         else ceil(
                greatest(min_order_qty,
                         avg_daily_units * target_days_cover + safety_stock - on_hand_qty)
                / case_pack_qty) * case_pack_qty
    end as recommended_order_qty,
    on_hand_qty <= reorder_point                     as needs_reorder,
    case when avg_daily_units > 0 and on_hand_qty / avg_daily_units < lead_time_days
         then true else false end                    as stockout_risk
from policy
