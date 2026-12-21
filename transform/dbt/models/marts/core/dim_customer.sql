-- PERSON grain — one row per customer_unique_id.
--
-- The old dim_customers had one row per per-order customer_id (199,997 rows for 129,699
-- people) while carrying person-level lifetime metrics, so summing lifetime_value returned
-- 133.6M against 67.7M of actual revenue — a 1.975x fanout. Any join to it double-counted
-- money. Person grain is enforced by a uniqueness test in marts.yml.
with orders as (
    select
        c.customer_unique_id,
        o.order_id,
        o.purchased_at,
        o.order_status
    from {{ ref('stg_mysql_orders') }} o
    join {{ ref('stg_mysql_customers') }} c using (customer_id)
),
-- Take net_revenue straight from fact_orders rather than re-deriving it from lines, so
-- sum(dim_customer.lifetime_net_revenue) reconciles EXACTLY to sum(fact_orders.net_revenue).
-- That equality is asserted as a test; it is the guard against the old 1.975x fanout.
line_value as (
    select order_id, net_revenue
    from {{ ref('fact_orders') }}
),
per_person as (
    select
        o.customer_unique_id,
        count(distinct o.order_id)                                          as total_orders,
        count(distinct o.order_id) filter (where o.order_status = 'delivered') as delivered_orders,
        sum(coalesce(l.net_revenue, 0))                                     as lifetime_net_revenue,
        min(o.purchased_at)                                     as first_order_at,
        max(o.purchased_at)                                     as last_order_at
    from orders o
    left join line_value l using (order_id)
    group by 1
)
select
    p.customer_unique_id,
    coalesce(ct.state, g.state)               as state,
    coalesce(ct.city, g.city)                 as city,
    ct.contact_id,
    ct.lifecycle_stage,
    ct.acquisition_source,
    ct.loyalty_tier,
    p.total_orders,
    p.delivered_orders,
    round(p.lifetime_net_revenue, 2)          as lifetime_net_revenue,
    p.first_order_at,
    p.last_order_at,
    date_diff('day', cast(p.last_order_at as date),
              (select max(cast(purchased_at as date))
               from {{ ref('stg_mysql_orders') }}))  as recency_days,
    p.total_orders >= 2                       as is_repeat_customer
from per_person p
left join {{ ref('stg_crm_contacts') }} ct using (customer_unique_id)
left join (
    select customer_unique_id, any_value(state) as state, any_value(city) as city
    from {{ ref('stg_mysql_customers') }} group by 1
) g using (customer_unique_id)
