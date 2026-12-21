-- CSAT is generated FROM delivery lateness, so the service->satisfaction relationship
-- UC10 claims is real in the data (on-time ~4.46 vs late ~2.65) rather than asserted.
select
    csat_id, order_id,
    cast(csat_score as integer) as csat_score,
    cast(days_late as double)   as days_late,
    cast(survey_date as date)   as survey_date
from {{ source('bronze', 'support_csat') }}
