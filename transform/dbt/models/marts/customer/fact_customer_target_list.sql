-- UC03 output: an actionable, consent-aware target list, not just a segment count.
select
    r.customer_unique_id,
    r.rfm_segment,
    r.state,
    r.lifetime_net_revenue,
    r.recency_days,
    r.total_orders,
    r.is_churned,
    cn.email_opt_in,
    cn.sms_opt_in,
    case r.rfm_segment
        when 'at_risk_high_value' then 'win_back_high_touch'
        when 'at_risk'            then 'win_back_discount'
        when 'champions'          then 'loyalty_reward'
        when 'loyal'              then 'cross_sell'
        when 'new_or_promising'   then 'onboarding_nurture'
        when 'needs_attention'    then 'reengagement'
        else 'suppress'
    end as recommended_action,
    -- Priority = value at stake, so the list sorts by what is worth saving.
    round(r.lifetime_net_revenue * case when r.is_churned then 0.5 else 1.0 end, 2)
        as priority_value_brl
from {{ ref('fact_customer_rfm') }} r
left join {{ ref('stg_crm_consent') }} cn using (customer_unique_id)
where r.rfm_segment <> 'hibernating'
