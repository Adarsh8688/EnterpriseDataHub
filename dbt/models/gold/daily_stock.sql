select i.snapshot_date, i.warehouse_id, w.warehouse_name,
       sum(i.on_hand) as on_hand, sum(i.reserved) as reserved,
       sum(i.available_units) as available_units,
       count(*) filter (where i.available_units = 0) as out_of_stock_products
from {{ ref('fact_inventory') }} i
join {{ ref('dim_warehouse') }} w using (warehouse_id)
group by i.snapshot_date, i.warehouse_id, w.warehouse_name
