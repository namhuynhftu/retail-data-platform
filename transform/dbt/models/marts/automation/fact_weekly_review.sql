-- UC07. The persisted weekly report: KPI, prior week, delta, and the anomaly count that
-- week. This is the artifact the agent reads out — it does not recompute the business.
with weekly as (
    select date_trunc('week', metric_date) as report_week, metric_name,
           avg(metric_value) as metric_value
    from {{ ref('fact_metric_daily') }}
    group by 1,2
),
with_prior as (
    select *, lag(metric_value) over (partition by metric_name order by report_week) as prior_value
    from weekly
),
anomalies as (
    select date_trunc('week', detected_on) as report_week, metric_name,
           count(*) as anomaly_count,
           count(*) filter (where severity = 'critical') as critical_count
    from {{ ref('fact_anomaly_event') }}
    group by 1,2
)
select
    w.report_week,
    w.metric_name,
    round(w.metric_value, 4)                                          as metric_value,
    round(w.prior_value, 4)                                           as prior_value,
    round(w.metric_value - w.prior_value, 4)                          as delta,
    round((w.metric_value - w.prior_value) / nullif(w.prior_value, 0), 4) as delta_pct,
    coalesce(a.anomaly_count, 0)                                      as anomaly_count,
    coalesce(a.critical_count, 0)                                     as critical_count,
    cd.definition                                                     as metric_definition,
    cd.owner                                                          as metric_owner,
    'weekly_review_v1'                                                as report_version
from with_prior w
left join anomalies a using (report_week, metric_name)
left join {{ ref('stg_config_metric_definitions') }} cd on cd.metric_name = w.metric_name
