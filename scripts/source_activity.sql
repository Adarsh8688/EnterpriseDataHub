BEGIN READ ONLY;
SELECT s.name AS source, latest.status AS latest_run,
       latest.started_at AS latest_start, latest.finished_at AS latest_finish,
       (SELECT max(r.finished_at) FROM platform.pipeline_runs r
        WHERE r.source_id = s.id AND r.status = 'succeeded') AS last_success,
       q.last_checked_at AS last_quality_check
FROM platform.data_sources s
LEFT JOIN platform.quality_monitor q ON q.source = s.name
LEFT JOIN LATERAL (
    SELECT status, started_at, finished_at FROM platform.pipeline_runs
    WHERE source_id = s.id ORDER BY started_at DESC, id DESC LIMIT 1
) latest ON true
ORDER BY s.name;
COMMIT;
