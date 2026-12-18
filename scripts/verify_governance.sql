BEGIN READ ONLY;
DO $audit$
DECLARE
    policy record;
    rel record;
    allowed boolean;
    matched integer;
BEGIN
    FOR policy IN
        SELECT * FROM (VALUES
            ('hub_status', ARRAY['fact_sales','fact_inventory','dim_customer','dim_warehouse']),
            ('hub_powerbi', ARRAY['dim_customer','dim_date','dim_product','dim_warehouse',
                                  'fact_inventory','fact_sales','daily_stock','monthly_sales']),
            ('hub_ai_reader', ARRAY['monthly_sales','daily_stock']),
            ('hub_ai_runtime', ARRAY[]::text[])
        ) AS matrix(actor, permitted)
    LOOP
        IF NOT EXISTS (
            SELECT FROM pg_roles WHERE rolname = policy.actor
            AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
            AND rolcanlogin = (policy.actor <> 'hub_ai_reader')
        ) THEN
            RAISE EXCEPTION 'Missing or unexpected role attributes for %', policy.actor;
        END IF;
        IF has_schema_privilege(policy.actor::name, 'gold', 'CREATE')
           OR has_schema_privilege(policy.actor::name, 'gold', 'USAGE') <>
              (cardinality(policy.permitted) > 0) THEN
            RAISE EXCEPTION 'Unexpected Gold schema access for %', policy.actor;
        END IF;
        matched := 0;
        FOR rel IN SELECT oid, relname FROM pg_class
                   WHERE relnamespace = 'gold'::regnamespace
                   AND relkind IN ('r','p','m','v','f')
        LOOP
            allowed := rel.relname::text = ANY(policy.permitted);
            IF has_table_privilege(policy.actor::name, rel.oid, 'SELECT') <> allowed
               OR has_any_column_privilege(policy.actor::name, rel.oid, 'SELECT') <> allowed
               OR has_any_column_privilege(policy.actor::name, rel.oid, 'INSERT,UPDATE,REFERENCES,SELECT WITH GRANT OPTION')
               OR has_table_privilege(policy.actor::name, rel.oid, 'DELETE,TRUNCATE,TRIGGER') THEN
                RAISE EXCEPTION 'Unexpected access for % on gold.%', policy.actor, rel.relname;
            END IF;
            IF allowed THEN
                matched := matched + 1;
            END IF;
        END LOOP;
        IF matched <> cardinality(policy.permitted) THEN
            RAISE EXCEPTION 'Missing required Gold relations for %', policy.actor;
        END IF;
        RAISE NOTICE '% verified % readable Gold relations', policy.actor, matched;
    END LOOP;
    IF NOT EXISTS (
        SELECT FROM pg_auth_members
        WHERE member = 'hub_ai_runtime'::regrole AND roleid = 'hub_ai_reader'::regrole
          AND set_option AND NOT inherit_option AND NOT admin_option
    ) OR EXISTS (
        SELECT FROM pg_auth_members
        WHERE member IN ('hub_ai_runtime'::regrole, 'hub_ai_reader'::regrole,
                         'hub_powerbi'::regrole, 'hub_status'::regrole)
          AND NOT (member = 'hub_ai_runtime'::regrole AND roleid = 'hub_ai_reader'::regrole
                   AND set_option AND NOT inherit_option AND NOT admin_option)
    ) THEN
        RAISE EXCEPTION 'Unexpected reporting role membership';
    END IF;
END $audit$;
COMMIT;
