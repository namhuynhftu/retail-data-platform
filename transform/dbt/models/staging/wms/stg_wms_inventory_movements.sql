-- Movement ledger. Snapshots are DERIVED from this (fact_inventory_snapshot), so the
-- balance always reconciles to opening + sum(deltas) instead of being drawn independently.
select
    movement_id, store_id, product_id,
    cast(movement_date as date)     as movement_date,
    movement_type,
    cast(quantity_delta as integer) as quantity_delta,
    cast(balance_after as integer)  as balance_after
from {{ source('bronze', 'wms_inventory_movements') }}
