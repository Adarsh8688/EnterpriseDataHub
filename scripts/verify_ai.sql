BEGIN READ ONLY;
SET LOCAL ROLE hub_ai_reader;
DO $$
DECLARE
    r record;
    expected boolean;
BEGIN
    IF current_user <> 'hub_ai_reader' OR EXISTS (
        SELECT FROM pg_roles WHERE rolname = current_user AND
        (rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls)
    ) OR EXISTS (
        SELECT FROM pg_namespace WHERE nspname IN ('bronze','silver','platform')
        AND has_schema_privilege(oid, 'USAGE')
    ) OR has_schema_privilege('gold', 'CREATE') THEN
        RAISE EXCEPTION 'Unexpected AI role or schema permissions';
    END IF;
    FOR r IN
        SELECT c.oid, c.relname, n.nspname FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('gold','bronze','silver','platform','public')
          AND c.relkind IN ('r','p','v','m','f')
    LOOP
        expected := r.nspname = 'gold' AND r.relname IN ('monthly_sales','daily_stock');
        IF has_any_column_privilege(r.oid, 'SELECT') <> expected
           OR has_any_column_privilege(r.oid, 'INSERT,UPDATE,REFERENCES')
           OR has_table_privilege(r.oid, 'DELETE,TRUNCATE,TRIGGER') THEN
            RAISE EXCEPTION 'Unexpected AI privileges on %.%', r.nspname, r.relname;
        END IF;
    END LOOP;
    BEGIN
        PERFORM 1 FROM gold.fact_sales LIMIT 1;
        RAISE EXCEPTION 'Unexpected access to invoice lines';
    EXCEPTION WHEN insufficient_privilege THEN
        NULL;
    END;
END $$;
SELECT month_start, region, invoices, units_sold, revenue_eur
FROM gold.monthly_sales ORDER BY month_start, region LIMIT 5;
SELECT snapshot_date, warehouse_name, on_hand, reserved, available_units
FROM gold.daily_stock ORDER BY snapshot_date DESC, warehouse_name LIMIT 5;
COMMIT;
