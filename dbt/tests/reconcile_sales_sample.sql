-- Isolate the bundled fixture from synthetic batches inserted by pytest.
with totals as (
    select b.id, count(*) as line_count, sum(s.revenue_eur) as revenue
    from {{ ref('stg_sales') }} s
    join {{ source('platform', 'ingestion_batches') }} b on b.id = s.batch_id
    -- Git checkouts can use LF or CRLF line endings.
    where b.sha256 in (
        '7f48335aa6ab5b4df1a5076d80a8406b1f223af1b501826ed431b826f1d1f352',
        '21df4ccfe803588af58a983aa876d64d23da88da5d46d2efab3fd5876b2b157c'
    )
    group by b.id
)
select * from totals
where line_count <> 12 or revenue is distinct from 24905.36
union all
select null, 0, null where not exists (select 1 from totals)
