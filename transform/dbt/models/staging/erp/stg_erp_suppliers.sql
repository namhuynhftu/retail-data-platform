select
    supplier_id, supplier_name, state, incoterm,
    cast(reliability_score as double)         as reliability_score,
    cast(payment_terms_days as integer)       as payment_terms_days,
    cast(freight_cost_per_kg as decimal(10,2)) as freight_cost_per_kg
from {{ source('bronze', 'erp_suppliers') }}
