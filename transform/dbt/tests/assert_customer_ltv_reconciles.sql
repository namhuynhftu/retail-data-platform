-- The person dimension must not fan out revenue. This is the guard against the original
-- 1.975x defect (dim LTV 133.6M vs fact net revenue 67.7M).
select 'ltv_mismatch' as failure,
       (select sum(lifetime_net_revenue) from {{ ref('dim_customer') }}) as dim_ltv,
       (select sum(net_revenue) from {{ ref('fact_orders') }})           as fact_net_revenue
where abs((select sum(lifetime_net_revenue) from {{ ref('dim_customer') }})
        - (select sum(net_revenue) from {{ ref('fact_orders') }})) > 1
