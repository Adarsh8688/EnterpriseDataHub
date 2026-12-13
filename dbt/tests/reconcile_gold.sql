with revenue as (
    select sum(revenue_eur) as total from {{ ref('sales_lines') }}
), reported as (
    select sum(revenue_eur) as total from {{ ref('monthly_sales') }}
), stock as (
    select snapshot_date, sum(available_units) as units
    from {{ ref('stg_inventory') }} group by snapshot_date
), reported_stock as (
    select snapshot_date, sum(available_units) as units
    from {{ ref('daily_stock') }} group by snapshot_date
)
select 'revenue' as mismatch from revenue r cross join reported m
where r.total is distinct from m.total
union all
select 'stock ' || snapshot_date::text
from stock s full join reported_stock t using (snapshot_date)
where s.units is distinct from t.units
