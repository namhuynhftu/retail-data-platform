-- UC12. Log-log elasticity per category: ln(units) ~ ln(price).
--
-- On this dataset the honest answer is that elasticity is NOT estimable: category-week
-- price variation is driven by product mix rather than by demand response, so r2 comes out
-- near zero and most coefficients have the wrong sign. The model therefore publishes the
-- diagnosis alongside the coefficient and marks confidence explicitly, so the serving layer
-- can decline the question and say why. Emitting a confident elasticity from an r2 of 0.01
-- would be exactly the "confidently wrong number" this platform exists to prevent.
select
    category_english,
    count(*)                                                          as weeks_observed,
    round(regr_slope(ln(units), ln(avg_selling_price)), 4)            as price_elasticity,
    round(regr_r2(ln(units), ln(avg_selling_price)), 4)               as r_squared,
    round(avg(avg_selling_price), 2)                                  as avg_price,
    round(avg(units), 1)                                              as avg_weekly_units,
    round(avg(discount_depth), 4)                                     as avg_discount_depth,
    case
        when count(*) < 52 then 'insufficient_history'
        when regr_r2(ln(units), ln(avg_selling_price)) < 0.15 then 'no_price_signal'
        when regr_slope(ln(units), ln(avg_selling_price)) >= 0 then 'wrong_sign'
        when regr_r2(ln(units), ln(avg_selling_price)) < 0.30 then 'weak_fit'
        else 'usable'
    end                                                               as confidence,
    case
        when count(*) < 52 then 'Fewer than 52 weeks of history.'
        when regr_r2(ln(units), ln(avg_selling_price)) < 0.15
            then 'Price explains <15% of unit variance; observed price moves reflect product ' ||
                 'mix, not demand response. Do not price on this.'
        when regr_slope(ln(units), ln(avg_selling_price)) >= 0
            then 'Coefficient is positive, which is economically implausible for own-price ' ||
                 'elasticity; likely confounded by seasonality.'
        when regr_r2(ln(units), ln(avg_selling_price)) < 0.30 then 'Weak fit; directional only.'
        else 'Fit acceptable for directional pricing decisions.'
    end                                                               as confidence_reason,
    'loglog_ols_v1'                                                   as model_version
from {{ ref('fact_price_history') }}
where units > 0 and avg_selling_price > 0
group by 1
having count(*) >= 20
