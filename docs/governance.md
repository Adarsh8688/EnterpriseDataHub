# Gold reporting access

Run after dbt build on PostgreSQL 16 or later. Foundation runs this check on
the materialized models. In PowerShell from the repository root, run

    Get-Content -Raw scripts/verify_governance.sql | docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U postgres -d enterprisehub
    if ($LASTEXITCODE) { throw "Gold access verification failed" }

| Role | Expected direct or inherited Gold reads |
| --- | --- |
| hub_status | fact_sales, fact_inventory, dim_customer, dim_warehouse |
| hub_powerbi | The four API inputs plus dim_date, dim_product, daily_stock, monthly_sales |
| hub_ai_reader | daily_stock, monthly_sales |
| hub_ai_runtime | None until the transaction switches to hub_ai_reader |

The read-only check compares effective table and column privileges, Gold schema
access, role attributes and direct memberships. It also checks required object
names. Review any failure against migrations and dbt grants before changing
permissions. A successful run ends in COMMIT. It does not evaluate function
access, row policies, data content or other schemas. Keep the existing login
and aggregate report checks.
