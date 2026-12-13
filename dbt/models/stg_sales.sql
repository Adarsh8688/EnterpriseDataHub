with lines as (
    select
        batch_id, record_number,
        nullif(trim(payload->>'invoice_id'), '') as invoice_id,
        (payload->>'line_number')::integer as line_number,
        (payload->>'invoice_date')::date as invoice_date,
        payload->>'customer_id' as customer_id,
        payload->>'product_id' as product_id,
        (payload->>'quantity')::integer as quantity,
        (payload->>'unit_price_eur')::numeric(16, 2) as unit_price_eur,
        upper(trim(payload->>'currency')) as currency
    from {{ source('bronze', 'sales_records') }}
)
select lines.*, case when currency = 'EUR' then quantity * unit_price_eur end as revenue_eur
from lines
