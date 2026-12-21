select
    p.product_id,
    p.product_category_name,
    coalesce(t.product_category_name_english, p.product_category_name) as category_english,
    p.product_weight_g,
    st.supplier_id,
    st.lead_time_days_mean,
    st.lead_time_days_stddev,
    st.min_order_qty,
    st.case_pack_qty,
    pl.list_price                                          as current_list_price
from {{ ref('stg_mysql_products') }} p
left join {{ ref('stg_mysql_product_categories') }} t
       on t.product_category_name = p.product_category_name
-- A dimension is one row per product, full stop. The ERP can legitimately list several
-- suppliers for a product, so pick ONE primary (shortest lead time, then lowest cost,
-- then supplier_id for determinism) rather than letting the join fan the dimension out.
left join (
    select * exclude (rn) from (
        select st.*,
               row_number() over (
                   partition by product_id
                   order by lead_time_days_mean, unit_cost_brl, supplier_id
               ) as rn
        from {{ ref('stg_erp_supplier_terms') }} st
    ) where rn = 1
) st using (product_id)
left join (
    select product_id, max(list_price) as list_price
    from {{ ref('stg_ecom_price_list') }} group by 1
) pl using (product_id)
