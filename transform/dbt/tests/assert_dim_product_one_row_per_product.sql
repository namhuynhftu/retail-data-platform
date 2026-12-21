-- A dimension is one row per product. The ERP can list several suppliers for a product, and
-- joining that raw fanned dim_product to 2x (65,501 rows for 32,951 products).
select product_id, count(*) as n
from {{ ref('dim_product') }}
group by 1 having count(*) > 1
