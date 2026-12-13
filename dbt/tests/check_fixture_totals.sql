{{ config(enabled=var('verify_demo', false)) }}
with expected as (
    select * from (values (date '2026-01-01', 3446), (date '2026-01-02', 2620))
        as fixture(snapshot_date, units)
), daily as (
    select snapshot_date, count(*) as snapshots, sum(available_units) as units
    from {{ ref('stg_inventory') }}
    group by snapshot_date
)
select 'stock' as mismatch
from expected e full join daily d using (snapshot_date)
where d.snapshots is distinct from 48 or e.units is distinct from d.units
union all
select 'sales' from {{ ref('sales_lines') }}
having count(*) <> 12 or sum(revenue_eur) is distinct from 24905.36
union all
select 'customers' from {{ ref('stg_customers') }}
having count(*) <> 80
