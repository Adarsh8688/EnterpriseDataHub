-- The simulated CRM emits an increasing event ID for each customer change.
with changes as (
    select
        event_id, page_id,
        nullif(trim(payload->>'customer_id'), '') as customer_id,
        nullif(trim(payload->>'region'), '') as region,
        nullif(trim(payload->>'segment'), '') as segment
    from {{ source('bronze', 'crm_events') }}
)
select distinct on (customer_id) *
from changes
order by customer_id, event_id desc
