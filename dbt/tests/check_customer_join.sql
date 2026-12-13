with before_join as (
    select count(*) as lines, sum(revenue_eur) as revenue
    from {{ ref('sales_lines') }}
), after_join as (
    select count(*) as lines, sum(s.revenue_eur) as revenue
    from {{ ref('sales_lines') }} s
    join {{ ref('stg_customers') }} c using (customer_id)
)
select b.lines, b.revenue, a.lines as joined_lines, a.revenue as joined_revenue
from before_join b cross join after_join a
where b.lines = 0 or b.lines <> a.lines or b.revenue is distinct from a.revenue
