select 'sales' as duplicate_fact from {{ ref('fact_sales') }}
group by invoice_id, line_number having count(*) > 1
union all
select 'inventory' from {{ ref('fact_inventory') }}
group by snapshot_date, warehouse_id, product_id having count(*) > 1
