select distinct on (s.invoice_id, s.line_number) s.*, b.ingested_at
from {{ ref('stg_sales') }} s
join {{ source('platform', 'ingestion_batches') }} b on b.id = s.batch_id
where b.filename = '{{ var("sales_file", "erp_sales.csv") | replace("'", "''") }}'
order by s.invoice_id, s.line_number, b.ingested_at desc, s.batch_id desc, s.record_number desc
