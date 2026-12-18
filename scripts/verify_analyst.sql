BEGIN READ ONLY;
DO $$
BEGIN
    IF session_user <> 'hub_ai_runtime'
       OR current_setting('default_transaction_read_only') <> 'on'
       OR EXISTS (
           SELECT 1 FROM pg_catalog.pg_class c
           JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'gold' AND c.relkind IN ('r','v','m','p','f')
             AND has_table_privilege(c.oid, 'SELECT')
       )
       OR has_schema_privilege('platform', 'USAGE') THEN
        RAISE EXCEPTION 'Unexpected analyst login permissions';
    END IF;
END $$;
SET LOCAL ROLE hub_ai_reader;
SELECT count(*) AS sales_groups FROM gold.monthly_sales;
SELECT count(*) AS stock_groups FROM gold.daily_stock;
COMMIT;
SELECT current_user AS restored_login;
