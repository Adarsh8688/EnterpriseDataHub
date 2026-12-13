DO $$
DECLARE
    src record;
    rid bigint;
    bid bigint;
    pid bigint;
    result bigint;
    clean bigint;
    key_id bigint;
BEGIN
    FOR src IN SELECT q.id, q.source_id, s.name
               FROM platform.quality_rules q JOIN platform.data_sources s ON s.id=q.source_id
               WHERE q.code='payload_object' AND q.version=1
    LOOP
        INSERT INTO platform.pipeline_runs(source_id,status)
        VALUES (src.source_id,'running') RETURNING id INTO rid;
        bid := NULL;
        pid := NULL;
        key_id := 1;
        IF src.name='crm_customers' THEN
            INSERT INTO bronze.crm_pages(run_id,after_event,sha256,response_bytes)
            VALUES (rid,0,repeat(md5(gen_random_uuid()::text),2),'') RETURNING id INTO pid;
            key_id := 8000000000000000000 + pid;
            INSERT INTO bronze.crm_events VALUES (key_id,pid,'null');
        ELSE
            INSERT INTO platform.ingestion_batches(source_id,run_id,sha256,filename,original_bytes)
            VALUES (src.source_id,rid,repeat(md5(gen_random_uuid()::text),2),'test','')
            RETURNING id INTO bid;
            IF src.name='erp_sales' THEN
                INSERT INTO bronze.sales_records VALUES (bid,1,'null');
            ELSE
                INSERT INTO bronze.inventory_records VALUES (bid,1,'null');
            END IF;
        END IF;
        INSERT INTO platform.quality_results(rule_id,run_id,batch_id,page_id,checked_count,failed_count)
        VALUES (src.id,rid,bid,pid,1,1) RETURNING id INTO result;
        INSERT INTO platform.quality_incidents(result_id) VALUES (result);
        INSERT INTO platform.quality_quarantine(result_id,record_key) VALUES (result,key_id);
        IF (SELECT score_pct FROM platform.quality_scores WHERE result_id=result) IS DISTINCT FROM 0 THEN
            RAISE EXCEPTION 'Incorrect failure score';
        END IF;
        BEGIN
            INSERT INTO platform.quality_quarantine(result_id,record_key) VALUES (result,key_id+1);
            RAISE EXCEPTION 'Accepted missing record';
        EXCEPTION WHEN check_violation THEN NULL;
        END;
        BEGIN
            INSERT INTO platform.quality_results(rule_id,run_id,batch_id,page_id,checked_count,failed_count)
            VALUES (src.id,rid,bid,pid,1,1);
            RAISE EXCEPTION 'Accepted duplicate';
        EXCEPTION WHEN unique_violation THEN NULL;
        END;
        INSERT INTO platform.pipeline_runs(source_id,status)
        VALUES (src.source_id,'running') RETURNING id INTO rid;
        BEGIN
            INSERT INTO platform.quality_results(rule_id,run_id,batch_id,page_id,checked_count,failed_count)
            SELECT id,rid,bid,pid,1,0 FROM platform.quality_rules WHERE source_id<>src.source_id LIMIT 1;
            RAISE EXCEPTION 'Accepted wrong source';
        EXCEPTION WHEN check_violation THEN NULL;
        END;
        BEGIN
            INSERT INTO platform.quality_results(rule_id,run_id,batch_id,page_id,checked_count,failed_count)
            VALUES (src.id,rid,bid,pid,1,2);
            RAISE EXCEPTION 'Accepted impossible counts';
        EXCEPTION WHEN check_violation THEN NULL;
        END;
        INSERT INTO platform.quality_results(rule_id,run_id,batch_id,page_id,checked_count,failed_count)
        VALUES (src.id,rid,bid,pid,0,0) RETURNING id INTO clean;
        IF (SELECT score_pct FROM platform.quality_scores WHERE result_id=clean) IS NOT NULL THEN
            RAISE EXCEPTION 'Empty sample has score';
        END IF;
        BEGIN
            INSERT INTO platform.quality_incidents(result_id) VALUES (clean);
            RAISE EXCEPTION 'Accepted false incident';
        EXCEPTION WHEN check_violation THEN NULL;
        END;
    END LOOP;
    IF (SELECT count(*) FROM platform.quality_rules WHERE code='payload_object' AND version=1) <> 3
       OR has_table_privilege('hub_status','platform.quality_quarantine','SELECT')
       OR has_table_privilege('hub_ingest','platform.quality_results','UPDATE') THEN
        RAISE EXCEPTION 'Invalid seed or permissions';
    END IF;
END
$$;
