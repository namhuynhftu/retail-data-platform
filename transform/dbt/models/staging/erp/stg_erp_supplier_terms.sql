-- Lead time, MOQ and case pack: the planning inputs UC04/UC05 cannot work without.
select
    product_id, supplier_id,
    cast(lead_time_days_mean as double)   as lead_time_days_mean,
    cast(lead_time_days_stddev as double) as lead_time_days_stddev,
    cast(min_order_qty as integer)        as min_order_qty,
    cast(case_pack_qty as integer)        as case_pack_qty,
    cast(unit_cost_brl as decimal(12,2))  as unit_cost_brl
from {{ source('bronze', 'erp_supplier_terms') }}
