select product_id from {{ ref('stg_inventory') }}
union
select product_id from {{ ref('sales_lines') }}
