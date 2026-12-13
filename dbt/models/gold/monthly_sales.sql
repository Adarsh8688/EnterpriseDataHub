select d.month_start, c.region, count(distinct s.invoice_id) as invoices,
       sum(s.quantity) as units_sold, sum(s.revenue_eur) as revenue_eur
from {{ ref('fact_sales') }} s
join {{ ref('dim_date') }} d on d.calendar_date = s.invoice_date
join {{ ref('dim_customer') }} c using (customer_id)
group by d.month_start, c.region
