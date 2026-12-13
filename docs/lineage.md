# Sales and stock lineage

The demo uses three synthetic feeds. Each Gold fact retains the Bronze batch and record number. Customer attributes reflect the latest CRM event, so a region reassignment can change the regional breakdown on the next build.

```mermaid
flowchart TD
    A[ERP invoice CSV] --> B[bronze.sales_records]
    B --> C[silver.stg_sales] --> D[silver.sales_lines]
    D --> E[gold.fact_sales] --> F[gold.monthly_sales]
    G[CRM REST pages] --> H[bronze.crm_events]
    H --> I[silver.stg_customers] --> J[gold.dim_customer] --> F
    D --> K[gold.dim_date] --> F
    L[Warehouse Excel] --> M[bronze.inventory_records]
    M --> N[silver.stg_inventory] --> O[gold.fact_inventory] --> P[gold.daily_stock]
    N --> Q[gold.dim_warehouse] --> P
    N --> K
    N --> R[gold.dim_product]
    D --> R
```

## Trace a regional total to source records

This query lists the lines contributing to January's West revenue. Each file batch points to its original bytes in platform.ingestion_batches. Each CRM page points to the response bytes in bronze.crm_pages. Run with a database identity authorised to inspect Bronze metadata.

```sql
select s.invoice_id, s.line_number, s.revenue_eur, s.batch_id, s.record_number,
       b.filename, b.sha256, c.event_id, c.page_id
from gold.fact_sales s
join gold.dim_customer c using (customer_id)
join platform.ingestion_batches b on b.id = s.batch_id
where c.region = 'West'
  and s.invoice_date >= date '2026-01-01' and s.invoice_date < date '2026-02-01'
order by s.invoice_id, s.line_number;
```

The sample returns three lines totalling EUR 11,082.88. For inventory, join gold.fact_inventory to bronze.inventory_records on both batch_id and record_number. Sum available_units across products within one date and warehouse. Each date is an independent balance.

## Source checks and generated docs

On Windows run `./scripts/verify-warehouse.ps1` from the project root after loading the demo feeds. The script runs freshness, the full demo build and documentation generation in sequence. It saves results under the ignored artifacts/dbt directory, including build_results.json and sources.json. To open the catalog, run `python -m http.server 8081 --bind 127.0.0.1 --directory artifacts/dbt` and visit http://127.0.0.1:8081.

Run `docker compose --profile analytics run --build --rm dbt source freshness` after the three feeds. The demo warns after 24 hours and fails after 48 hours since a successful source run. A never-loaded source fails. A replay counts as a successful poll. Historical invoice dates and upstream changes are separate from this measure. The check covers all successful runs under each source name, including test runs.

The Foundation workflow runs dbt docs generate and publishes the index, manifest and catalog as the dbt-lineage artifact. To browse a downloaded artifact, extract it, run `python -m http.server 8081 --bind 127.0.0.1` from its directory and open http://127.0.0.1:8081.
