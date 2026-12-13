select distinct warehouse_id,
    case warehouse_id when 'WH-HAM' then 'Hamburg' when 'WH-BER' then 'Berlin'
        else warehouse_id end as warehouse_name
from {{ ref('stg_inventory') }}
