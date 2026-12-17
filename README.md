# EnterpriseDataHub

A portfolio data platform for a simulated German manufacturer and distributor. The first business workflow reconciles sales and stock from separate operational systems. The foundation in this directory provides a PostgreSQL schema migration, a local FastAPI service, Compose and integration checks.

**Start here:** [product requirements, MVP and phase gates](docs/requirements.md) · [architecture, data flow and database grains](docs/architecture.md).

## Phase 1 development environment

Use Git, Docker Desktop with the Linux engine running (or Docker Engine on Linux), Docker Compose with support for service health conditions and `--wait`, and Python 3.12 for the credential helper. The API and test dependencies install inside the images. First build requires access to the Python package index and container registry. Run the following in the project directory.

1. Generate independent random local database credentials. The helper adds any missing credentials to the ignored .env file. On Windows use `py -3.12 scripts/configure.py`. On Linux use `python3.12 scripts/configure.py`.
2. Run `docker compose --profile test config -q` to validate interpolation and service dependencies.
3. Run `docker compose up --build --wait api` to initialise the named database volume, apply the migration and wait for API readiness.
4. Open [API documentation](http://127.0.0.1:58001/docs). GET /health should return alive. GET /ready should return ready and revision 0010. To choose another host port, set HUB_API_PORT in .env before startup. Use `docker compose port api 8000` to see the published address.
5. Run `docker compose --profile test run --build --rm tests` for the HTTP, database permissions and failure-path tests. Run `docker compose run --rm migrate alembic upgrade head` again to verify migration replay.
6. Run `docker compose down` when finished. The named database volume persists. Its initial credentials must match .env on restart.

For startup failures, use `docker compose ps -a` followed by `docker compose logs migrate` or `docker compose logs api`. An unavailable Linux-engine pipe means Docker Desktop must be running in Linux container mode. Keep .env private. This localhost foundation exposes only service health and OpenAPI. Authentication must land before business-data routes.

## Phase 2 — ERP sales CSV

The synthetic fixture has 12 invoice lines generated with seed 42. Every three lines form one invoice. Customer, product and invoice identifiers are fictional. Prices use EUR and dates follow the simulated order sequence. This fixture contains no public dataset rows. Wide World Importers remains the selected public reference for a later mapped import; its licence and release must be recorded before distribution.

Run these commands from the repository root, including on an existing Phase 1 installation. The setup step adds the ingestion login password. Compose applies revision 0002 to the existing database volume.

```powershell
python scripts/configure.py
docker compose up --build --wait api
docker compose --profile ingestion run --build --rm sales load /samples/erp_sales.csv
docker compose --profile ingestion run --rm sales load /samples/erp_sales.csv
docker compose --profile test run --build --rm tests
```

The two load results should report the same batch ID, 12 rows and different run IDs. On a fresh database the first reports replayed=false and the second replayed=true. Filenames are metadata; the source ID and SHA-256 of the original bytes identify each batch. Changed bytes create a new raw batch, even when invoice IDs overlap. Deduplication of business entities belongs to Silver. A structurally malformed CSV fails the run and rolls back its batch. Row-level business quarantine is a subsequent quality milestone.

To regenerate the fixture from an installed project environment, run `python -m enterprise_datahub.sales_csv generate data/samples/erp_sales.csv --rows 12 --seed 42`. The loader holds one file in memory and inserts records in groups of 500. Check dataset size before using it for large-file benchmarking.

## Phase 2 — paginated CRM

The internal crm-source service exposes /customers with an exclusive after cursor and a page limit. Its default 80 synthetic customer IDs match the ERP generator. Additional events update those customers. PostgreSQL stores the exact response bytes for each distinct nonempty page and the original JSON for each event. The event ID identifies an immutable change. The highest committed event ID is the incremental checkpoint. The loader retries transient HTTP errors up to three total attempts per page. A failed extraction rolls back the entire run's pages and events and records the failed run.

```powershell
docker compose up --build --wait api
docker compose --profile ingestion run --build --rm crm
docker compose --profile ingestion run --rm crm
docker compose --profile ingestion run --rm crm --full
docker compose --profile test run --build --rm tests
```

With a fresh CRM feed the first run inserts 80 events from four pages. The second returns cursor 80 and zero new events. Full replay retrieves the pages and verifies previously seen event payloads. To simulate new activity, set `$env:CRM_EVENT_COUNT = '90'`, run `docker compose --profile ingestion up -d --wait crm-source`, then repeat the incremental load. The ten new change events refer to existing customers. Remove the environment override after the exercise. This simulator assumes an append-only event history; upstream deletion detection and opaque vendor cursors are outside this connector's contract.

## Phase 2 — warehouse Excel

Run `docker compose up --build --wait api` to apply revision 0004. Run `docker compose --profile ingestion run --build --rm inventory` twice. With no filename the service generates a temporary synthetic workbook from seed 42. Each of the two dates has 24 products in Hamburg and Berlin, for 96 records in total. The second load should return the same batch ID with replayed=true. Run `docker compose --profile test run --build --rm tests` for the integrated checks.

For an existing workbook, put it in data/samples and pass its container path after inventory, for example `/samples/stock.xlsx`. Use a worksheet named Inventory with the headers snapshot_date, warehouse_id, product_id, on_hand and reserved in that order. The original workbook bytes are retained alongside the batch. A changed workbook creates a new batch. Use synthetic data for this demonstration.

## Phase 3 — first Silver model

Run `python scripts/configure.py` to add the dbt credential, then `docker compose up --build --wait api` to apply migrations through 0010. Load the sample with `docker compose --profile ingestion run --build --rm sales load /samples/erp_sales.csv`. Run `docker compose --profile analytics run --build --rm dbt build --select stg_sales` to create silver.stg_sales and run the checks. The sample has 12 invoice lines worth EUR 24,905.36. Reconciliation checks both Git line-ending variants independently by SHA-256. The staging view includes unheld rows from all batches, including synthetic test rows. The sales_lines view keeps the latest batch per invoice line. Gold reporting requires all three feeds.

## Silver customer and inventory checks

After loading the ERP sample, run these from the project directory.

```powershell
docker compose --profile ingestion run --build --rm crm
docker compose --profile ingestion run --build --rm inventory
docker compose --profile analytics run --build --rm dbt build --vars '{verify_demo: true}'
```

The demo checks 80 current customers, 12 invoice lines worth EUR 24,905.36, and 48 warehouse/product snapshots per date. Available units are 3,446 on 1 January and 2,620 on 2 January 2026. Compare days separately. Stock is a point-in-time balance.

The CRM view picks the highest event ID per customer. This gives current attributes only. File views use the latest ingestion time, batch ID and row number per business key. The demo selects erp_sales.csv and inventory.xlsx via the sales_file and inventory_file variables to exclude random test batches. Choose distinct filenames for different feeds. A byte-identical file first loaded under another name retains its first filename. Use verify_demo only with the bundled data.

## Gold reporting tables

See [data lineage and freshness checks](docs/lineage.md) for a trace from regional revenue to the source records.

The full build above creates four dimensions (customer, product, warehouse and calendar date), two facts and two reporting tables. Join fact_sales to customer, product and date at invoice-line grain. Join fact_inventory to warehouse, product and date at daily warehouse/product grain. Each fact carries its original batch ID and row number. Product IDs come from both feeds. The CRM provides current customer attributes only, so historical revenue uses the latest known region.

Use gold.monthly_sales for invoice counts, units sold and invoiced revenue by calendar month and region. Use gold.daily_stock for on-hand, reserved, available and out-of-stock counts per day and warehouse. Sum stock across warehouses within one date. These tables refresh on a successful dbt build.

```powershell
docker compose exec db psql -U postgres -d enterprisehub -c "SELECT * FROM gold.monthly_sales ORDER BY month_start, region"
docker compose exec db psql -U postgres -d enterprisehub -c "SELECT * FROM gold.daily_stock ORDER BY snapshot_date, warehouse_id"
```

## Repository setup

Use the project folder as repository root and main as the default branch. From a Git-writable checkout run the following after reviewing the file list. The ignore rules exclude local secrets, environments and bundles.

```sh
git init -b main
git add .
git diff --cached --stat
git commit -m "feat: establish PostgreSQL and FastAPI foundation"
gh repo create EnterpriseDataHub --public --source=. --remote=origin --push
```

The last command requires GitHub CLI authenticated to the intended account with repository creation permission. The workflow at .github/workflows/foundation.yml builds the stack and runs the same integration tests on pushes and pull requests. Require its integration job before merging once the first run succeeds.

## Progress checklist

| Gate | State at handoff |
|---|---|
| Scope, MVP, acceptance criteria, fact grains and architectural decisions recorded | Written |
| FastAPI service, migration, credentials helper, test suite and CI workflow | Implemented |
| Python syntax, credential creation and Compose model validation | See verification record below |
| Local Compose startup, API readiness and live pytest | Healthy on port 58001 at revision 0001. Five tests passed in 0.50 seconds. |
| Migration replay and restart with the existing volume | Passed in the Phase 1 hosted integration job at commit 2a95939. |
| Public repository and passing hosted CI | Phase 1 published and hosted integration passed at 2a95939. |
| Phase 2 ingestion | All 11 local Compose tests passed in 2.62 seconds at revision 0004. [Hosted replay checks passed](https://github.com/Adarsh8688/EnterpriseDataHub/actions/runs/49090903699) at 3efce2d. |

## Verification record

See [foundation checks and remaining evidence](docs/verification.md). Benchmark and business improvement claims will use measured results from reproducible fixtures. Portfolio metrics, dashboards and agents are scheduled deliverables.

## Phase 4.1 – Data quality database architecture

Revision 0007 adds the [quality registry and failure history](docs/quality.md).
Revision 0008 adds automatic quarantine on ingestion and filtered dbt inputs.

## Phase 4.5 - Quality monitoring

Revision 0009 adds three read-only [quality endpoints](docs/quality.md#phase-45--quality-monitoring-api).
The local API lists each source even before its first validation.

## Phase 4.6 - Local Airflow infrastructure

Follow the [Airflow setup and verification guide](docs/airflow.md).
The separate Compose project leaves the default warehouse stack unchanged.

## Phase 4.8 - End-to-end acceptance

The [Airflow acceptance workflow](.github/workflows/airflow.yml) runs a clean
synthetic load, retry drill, replay and Gold reconciliation independently
of the Foundation workflow. See [local verification](docs/airflow.md#phase-48---end-to-end-acceptance).

## Phase 5.1 - Power BI Desktop

[Connect Power BI to the Gold warehouse](docs/powerbi.md) with a dedicated
reporting login and an optional loopback-only PostgreSQL port.
