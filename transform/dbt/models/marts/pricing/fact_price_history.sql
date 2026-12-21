-- UC12. The price waterfall by category x week: list, realised, discount depth, units.
-- This is the table elasticity is estimated from.
select
    category_english,
    date_trunc('week', purchase_date)                          as week_start,
    sum(quantity)                                              as units,
    avg(list_price)                                            as avg_list_price,
    avg(net_unit_price)                                        as avg_selling_price,
    sum(discount_amount)                                       as discount_amount,
    sum(discount_amount) / nullif(sum(list_price * quantity), 0) as discount_depth,
    sum(net_item_revenue)                                      as net_revenue,
    sum(gross_margin)                                          as gross_margin,
    count(distinct promo_id)                                   as active_promos
from {{ ref('fact_order_items') }}
group by 1,2
