select metric_name, definition, owner, version, cast(effective_from as date) as effective_from
from {{ source('bronze', 'config_metric_definitions') }}
