BEGIN READ ONLY;
SET LOCAL statement_timeout = '5s';
WITH latest AS (
    SELECT r.status, r.finished_at, r.id, r.source_id
    FROM platform.pipeline_runs r JOIN platform.data_sources s ON s.id=r.source_id
    WHERE s.name='crm_customers' ORDER BY r.started_at DESC, r.id DESC LIMIT 1
), pages AS (
    SELECT page_id, count(*) AS events FROM bronze.crm_events GROUP BY page_id
), coverage AS (
    SELECT p.page_id, b.run_id, count(DISTINCT q.code) FILTER (
        WHERE q.source_id=l.source_id AND q.version=1 AND v.checked_count=p.events
          AND q.code IN ('payload_object','valid_customer_id','valid_region',
                         'valid_segment','valid_event_id','event_identity')
    ) AS rules
    FROM pages p JOIN bronze.crm_pages b ON b.id=p.page_id CROSS JOIN latest l
    LEFT JOIN platform.quality_results v ON v.page_id=p.page_id AND v.run_id=b.run_id
    LEFT JOIN platform.quality_rules q ON q.id=v.rule_id
    GROUP BY p.page_id, b.run_id
)
SELECT json_build_object(
    'status', l.status, 'finished', l.finished_at,
    'pages', (SELECT count(*) FROM coverage),
    'incomplete', (SELECT count(*) FROM coverage WHERE rules <> 6),
    'new_pages', (SELECT count(*) FROM coverage WHERE run_id=l.id)
) FROM latest l;
COMMIT;
