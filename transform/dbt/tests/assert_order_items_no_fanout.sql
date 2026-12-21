-- fact_order_items must be exactly one row per source line. An as-of cost join against
-- overlapping effective-date ranges silently fanned this to 2.3x, which inflated AOV from
-- 279 to 651. Any row here means the join lost its grain.
select 'fanout' as failure,
       (select count(*) from {{ ref('fact_order_items') }})   as fact_rows,
       (select count(*) from {{ ref('stg_ecom_order_lines') }}) as source_rows
where (select count(*) from {{ ref('fact_order_items') }})
   <> (select count(*) from {{ ref('stg_ecom_order_lines') }})
