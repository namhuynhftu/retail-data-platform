-- Thresholds are DATA, not code: an alert can cite the policy version it fired under.
select
    metric_name, grain, method,
    cast(threshold_value as double) as threshold_value,
    severity, owner,
    cast(effective_from as date)    as effective_from
from {{ source('bronze', 'config_anomaly_thresholds') }}
