# Architecture and database contract

## Initial decisions

| Decision | Reason and consequence |
|---|---|
| Python 3.12 and a modular application | Keep a common application language across API, ingestion and validation. Later Airflow and dbt services get independent dependency environments. |
| PostgreSQL 16, four schemas, named Docker volume | Use transactions and constraints across layers. The supported major receives minor updates via the image tag. Capture the tested image digest for a release. |
| FastAPI, Uvicorn, SQLAlchemy 2, Psycopg 3 | Expose typed HTTP and OpenAPI, parameterise DB access and use a bounded connection timeout. |
| Alembic for schemas and platform metadata | A one-shot migration job establishes readiness before the API starts. Later dbt owns analytical relations. |
| Compose, pytest and GitHub Actions | Run the same service-level checks on the developer machine and a hosted Linux runner. |
| Deterministic tools first | dbt owns metric SQL. Later agent tools use those definitions and the database enforces read permissions. The MVP can answer supported questions without sending records to an external provider. |

Version constraints are in pyproject.toml. They are compatibility ranges. Record resolved package versions and lock the tested environment before release. Reference pages: [PostgreSQL support](https://www.postgresql.org/support/versioning/), [FastAPI](https://pypi.org/project/fastapi/), [SQLAlchemy](https://pypi.org/project/SQLAlchemy/), [Psycopg](https://pypi.org/project/psycopg/), [Alembic](https://pypi.org/project/alembic/), [Uvicorn](https://pypi.org/project/uvicorn/), [pytest](https://pypi.org/project/pytest/), [Compose startup ordering](https://docs.docker.com/compose/how-tos/startup-order/).

## Target data flow

```mermaid
flowchart TD
    A["ERP CSV, CRM API, warehouse Excel"] --> B["Airflow and Python connectors"]
    B --> C["Bronze raw batches"]
    C --> D["Validation and entity matching"]
    D --> Q["Quarantine and quality incidents"]
    D --> S["Silver canonical records"]
    S --> G["dbt Gold facts and marts"]
    G --> BI["Power BI and Streamlit"]
    G --> T["Read-only agent tools"]
    T --> API["FastAPI and supervisor"]
    Q --> API
    API --> L["Approval and audit evidence"]
```

## Implemented foundation

Compose starts PostgreSQL, runs Alembic to revision 0001, then starts the local API. The database bootstrap creates a dedicated login for readiness checks. Only the migration service receives the database owner password. The API login can read the Alembic version. The database has no published host port.

| Schema | Ownership and contents |
|---|---|
| public | Alembic revision. API checks the expected version before reporting ready. |
| platform | Source registry with unique source name and enumerated kind. Each pipeline run references one source, has a constrained lifecycle and is indexed by source and start time. |
| bronze | Reserved for original payload, source, timestamp, batch and content identity. |
| silver | Reserved for accepted typed records, entity keys and effective timestamps. |
| gold | Reserved for dimensions, facts and KPI views used by BI and agents. |

```mermaid
erDiagram
    DATA_SOURCES ||--o{ PIPELINE_RUNS : supplies
    DATA_SOURCES {
        bigint id PK
        text name UK
        text kind
        timestamptz created_at
    }
    PIPELINE_RUNS {
        bigint id PK
        bigint source_id FK
        text status
        timestamptz started_at
        timestamptz finished_at
    }
```

## Warehouse design for subsequent migrations

| Fact | Grain and unique business key | Main dimensions |
|---|---|---|
| fact_sales | One posted invoice line per source, invoice ID and line number | Customer, product, date, sales region |
| fact_orders | One order header per source and order ID | Customer, order date, region |
| fact_inventory | One end-of-day snapshot per business date, warehouse and product | Date, warehouse, product |
| fact_shipments | One lifecycle event per shipment ID and event sequence | Warehouse, date, region |
| fact_returns | One received return line per return ID and line number | Customer, product, receiving warehouse, date |
| fact_procurement | One purchase order line per purchase order ID and line number | Supplier, product, department, date |
| fact_finance | One journal posting line per ledger, journal ID and line number | Department, date, employee where applicable |

Use an enterprise-wide key mapping for identifiers shared by multiple systems. Include source identity wherever business identifiers can collide. Preserve customer segment and region changes with Type 2 versions (surrogate key, effective interval, one current version); assign the dimension key valid on the transaction date. Build the product, supplier, warehouse, employee, department, region and date dimensions as their source contracts land.

Monthly invoiced revenue is the sum of posted net invoice-line amounts excluding VAT, after discounts, with credits signed. Gross profit subtracts matched cost of goods sold. Regional growth compares the same metric across consecutive Berlin calendar months; a zero prior period yields an undefined percentage. End-of-day available units equal on-hand less reserved units within one snapshot. Store the contributing transaction or snapshot IDs for reconciliation. The future dbt marts will implement these definitions.
