BEGIN READ ONLY;
DO $$
DECLARE
    rel text;
BEGIN
    IF current_user <> 'hub_powerbi'
       OR current_setting('default_transaction_read_only') <> 'on'
       OR has_schema_privilege('gold', 'CREATE')
       OR has_schema_privilege('bronze', 'USAGE')
       OR has_schema_privilege('silver', 'USAGE')
       OR has_schema_privilege('platform', 'USAGE') THEN
        RAISE EXCEPTION 'Unexpected reporting permissions';
    END IF;
    FOREACH rel IN ARRAY ARRAY['dim_customer','dim_date','dim_product','dim_warehouse',
                               'fact_inventory','fact_sales','daily_stock','monthly_sales']
    LOOP
        IF NOT has_table_privilege('gold.' || rel, 'SELECT')
           OR has_table_privilege('gold.' || rel, 'INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER') THEN
            RAISE EXCEPTION 'Check privileges for %', rel;
        END IF;
    END LOOP;
END $$;
SELECT current_user, current_database(), count(*) AS invoice_lines,
       count(DISTINCT invoice_id) AS invoices, sum(quantity) AS units_sold,
       sum(revenue_eur) AS revenue_eur
FROM gold.fact_sales;
SELECT snapshot_date, sum(available_units) AS available_units
FROM gold.daily_stock GROUP BY snapshot_date ORDER BY snapshot_date;
COMMIT;
