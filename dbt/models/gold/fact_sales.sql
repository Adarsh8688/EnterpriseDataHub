select invoice_id, line_number, invoice_date, customer_id, product_id,
       quantity, unit_price_eur, revenue_eur, batch_id, record_number
from {{ ref('sales_lines') }}
