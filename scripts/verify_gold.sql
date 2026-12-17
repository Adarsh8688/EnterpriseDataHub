BEGIN READ ONLY;
DO $$
BEGIN
    IF (SELECT count(*) FROM gold.dim_customer) <> 80
       OR (SELECT count(*) FROM gold.dim_product) <> 24
       OR (SELECT count(*) FROM gold.dim_warehouse) <> 2
       OR (SELECT count(*) FROM gold.fact_inventory) <> 96 THEN
        RAISE EXCEPTION 'Unexpected demo warehouse cardinality';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM gold.fact_sales
        HAVING count(*) = 12 AND count(DISTINCT invoice_id) = 4
           AND sum(quantity) = 87 AND sum(revenue_eur) = 24905.36
    ) OR NOT EXISTS (
        SELECT 1 FROM gold.monthly_sales
        HAVING sum(units_sold) = 87 AND sum(revenue_eur) = 24905.36
    ) THEN
        RAISE EXCEPTION 'Sales facts or reporting totals differ';
    END IF;
    IF EXISTS (
        WITH expected(day, units) AS (
            VALUES (date '2026-01-01',3446), (date '2026-01-02',2620)
        ), actual AS (
            SELECT snapshot_date, sum(available_units) AS units, count(*) AS warehouses
            FROM gold.daily_stock GROUP BY snapshot_date
        )
        SELECT FROM expected e FULL JOIN actual a ON a.snapshot_date=e.day
        WHERE a.units IS DISTINCT FROM e.units OR a.warehouses IS DISTINCT FROM 2
           OR e.day IS NULL
    ) THEN
        RAISE EXCEPTION 'Daily stock totals differ';
    END IF;
END $$;
COMMIT;
