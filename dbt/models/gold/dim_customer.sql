select customer_id, region, segment, event_id, page_id
from {{ ref('stg_customers') }}
