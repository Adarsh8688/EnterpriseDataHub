with snapshots as (
    select
        r.batch_id, r.record_number, b.ingested_at,
        (r.payload->>'snapshot_date')::date as snapshot_date,
        nullif(trim(r.payload->>'warehouse_id'), '') as warehouse_id,
        nullif(trim(r.payload->>'product_id'), '') as product_id,
        (r.payload->>'on_hand')::integer as on_hand,
        (r.payload->>'reserved')::integer as reserved
    from {{ source('bronze', 'inventory_records') }} r
    join {{ source('platform', 'ingestion_batches') }} b on b.id = r.batch_id
    where b.filename = '{{ var("inventory_file", "inventory.xlsx") | replace("'", "''") }}'
)
select distinct on (snapshot_date, warehouse_id, product_id)
    *, on_hand - reserved as available_units
from snapshots
order by snapshot_date, warehouse_id, product_id, ingested_at desc, batch_id desc, record_number desc
