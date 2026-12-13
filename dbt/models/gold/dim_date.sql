with dates as (
    select invoice_date as day from {{ ref('sales_lines') }}
    union all
    select snapshot_date from {{ ref('stg_inventory') }}
), bounds as (
    select min(day) as first_day, max(day) as last_day from dates
)
select first_day + offset_days as calendar_date,
       date_trunc('month', (first_day + offset_days)::timestamp)::date as month_start,
       extract(isodow from first_day + offset_days)::int as iso_weekday
from bounds cross join lateral generate_series(0, last_day - first_day) as days(offset_days)
