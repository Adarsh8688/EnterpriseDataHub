select *
from {{ ref('stg_inventory') }}
where available_units is null or reserved < 0 or available_units < 0
