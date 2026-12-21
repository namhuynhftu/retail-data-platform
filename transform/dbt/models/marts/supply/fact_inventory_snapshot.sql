-- UC04. Daily balance per store x product, DERIVED from the movement ledger, so the
-- snapshot always reconciles to opening + sum(deltas). The old fact_inventory kept only
-- the latest snapshot and dropped snapshot_date, which made history impossible.
with spine as (
    select store_id, product_id, movement_date, sum(quantity_delta) as delta
    from {{ ref('stg_wms_inventory_movements') }}
    group by 1,2,3
),
running as (
    select store_id, product_id, movement_date,
           sum(delta) over (partition by store_id, product_id
                            order by movement_date
                            rows between unbounded preceding and current row) as on_hand_qty
    from spine
),
velocity as (
    select store_id, product_id, movement_date,
           avg(units) over (partition by store_id, product_id order by movement_date
                            rows between 27 preceding and current row) as avg_daily_units
    from (
        select store_id, product_id, movement_date,
               sum(case when movement_type = 'sale' then -quantity_delta else 0 end) as units
        from {{ ref('stg_wms_inventory_movements') }}
        group by 1,2,3
    )
)
select
    r.store_id,
    r.product_id,
    r.movement_date                       as snapshot_date,
    r.on_hand_qty,
    coalesce(v.avg_daily_units, 0)        as avg_daily_units,
    case when coalesce(v.avg_daily_units, 0) > 0
         then r.on_hand_qty / v.avg_daily_units end as days_of_cover
from running r
left join velocity v using (store_id, product_id, movement_date)
