select
    campaign_id,
    campaign_name,
    objective,
    channel,
    product_category,
    cast(start_date as date)          as start_date,
    cast(end_date as date)            as end_date,
    cast(budget_brl as decimal(14,2)) as budget_brl
from {{ source('bronze', 'ads_campaigns') }}
