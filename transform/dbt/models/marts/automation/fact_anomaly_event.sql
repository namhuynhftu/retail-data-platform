-- UC06. Anomaly events, evaluated against the THRESHOLD CONFIG (a data source), so every
-- alert can cite the policy and owner it fired under.
with scored as (
    select
        m.metric_date, m.metric_name, m.metric_value, m.baseline_28d, m.stddev_28d,
        t.method, t.threshold_value, t.severity, t.owner,
        case when m.stddev_28d > 0
             then (m.metric_value - m.baseline_28d) / m.stddev_28d end as z_score
    from {{ ref('fact_metric_daily') }} m
    join {{ ref('stg_config_anomaly_thresholds') }} t using (metric_name)
    where m.baseline_28d is not null
)
select
    md5(metric_name || cast(metric_date as varchar))          as anomaly_id,
    metric_date                                               as detected_on,
    metric_name,
    metric_value                                              as observed_value,
    round(baseline_28d, 4)                                    as baseline_value,
    round(metric_value - baseline_28d, 4)                     as deviation,
    round((metric_value - baseline_28d) / nullif(baseline_28d, 0), 4) as deviation_pct,
    round(z_score, 3)                                         as z_score,
    method,
    threshold_value,
    severity,
    owner,
    case when metric_value < baseline_28d then 'drop' else 'spike' end as direction,
    'open'                                                    as state,
    'anomaly_rules_v1'                                        as rule_version
from scored
where (method = 'zscore'    and abs(z_score) >= threshold_value)
   -- Rate metrics breach in the direction that is bad for the business.
   or (method = 'threshold' and metric_name in ('cancel_rate', 'return_rate')
       and metric_value > threshold_value)
   or (method = 'threshold' and metric_name in ('on_time_rate', 'avg_csat', 'roas',
                                                'gross_margin_pct')
       and metric_value < threshold_value)
