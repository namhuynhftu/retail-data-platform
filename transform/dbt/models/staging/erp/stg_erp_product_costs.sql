-- EFFECTIVE-DATED cost. The old warehouse applied one latest cost to five years of sales,
-- which made every historical margin wrong. effective_to is null for the open period.
select
    product_id,
    cast(effective_from as date)           as effective_from,
    cast(nullif(effective_to, '') as date) as effective_to,
    cast(unit_cost_brl as decimal(12,2))   as unit_cost_brl,
    currency,
    supplier_id
from {{ source('bronze', 'erp_product_costs') }}
