select snapshot_date, warehouse_id, product_id, on_hand, reserved,
       available_units, batch_id, record_number
from {{ ref('stg_inventory') }}
