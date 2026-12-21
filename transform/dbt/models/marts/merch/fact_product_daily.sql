-- UC08. Product x date, with margin computed at the AS-OF cost already resolved on the
-- line, and revenue EXCLUDING freight. The old fact_product_margin was all-time, used one
-- cost for five years, and counted freight as revenue.
select
    product_id,
    category_english,
    purchase_date,
    date_trunc('month', purchase_date)                    as purchase_month,
    sum(quantity)                                         as units_sold,
    count(distinct order_id)                              as orders,
    sum(net_item_revenue)                                 as net_revenue,
    sum(discount_amount)                                  as discount_amount,
    sum(cogs)                                             as cogs,
    sum(gross_margin)                                     as gross_margin,
    sum(gross_margin) / nullif(sum(net_item_revenue), 0)  as margin_pct,
    avg(net_unit_price)                                   as avg_selling_price,
    avg(list_price)                                       as avg_list_price
from {{ ref('fact_order_items') }}
group by 1,2,3,4
