-- The checkup's operating limits are DATA, not code: a verdict cites the policy
-- row (and its owner) it fired under. metric_name speaks the semantic layer's
-- vocabulary, so the serving checkup engine maps check -> metric -> this row directly.
select
    metric_name,
    cast(limit_value as double)   as limit_value,
    severity,
    owner,
    cast(effective_from as date)  as effective_from
from {{ source('bronze', 'config_checkup_rules') }}
