# Architecture and database contract

## Local deployment

EnterpriseDataHub reconciles invoice lines, customer events and warehouse snapshots for
a simulated distributor. PostgreSQL 16 holds the warehouse. Airflow uses a separate
metadata database. Docker Compose runs both stacks.

### From source to warehouse

Solid arrows show data flow. Dashed arrows show checks that control publication.

```mermaid
flowchart TD
    subgraph ingest["Airflow · edh_ingest"]
        ERP["ERP · sales CSV"] --> S["load_sales"]
        CRM["CRM · paginated REST"] --> C["load_crm"]
        WH["Warehouse · Excel"] --> I["load_inventory"]
    end
    subgraph warehouse["PostgreSQL 16 · enterprisehub"]
        S --> B["Bronze · raw source records"]
        C --> B
        I --> B
        B --> V["Python validation"]
        V --> Q["Platform · checks, incidents and holds"]
        B --> ST["Silver · typed staging views"]
        ST --> G["Gold · 4 dimensions and 2 facts"]
        G --> M["Monthly sales and daily stock"]
    end
    Q -.-> Gate["quality_gate"]
    Gate -.-> Fresh["dbt_freshness"]
    Fresh -.-> Build["dbt_build"]
    Build -.-> ST
    Build -.-> G
    Build -.-> M
    classDef store fill:#e0f2fe,stroke:#0369a1,color:#082f49
    classDef guard fill:#fef3c7,stroke:#b45309,color:#451a03
    class B,ST,G,M store
    class Gate,Fresh,Q guard
```

All three loads must finish before the quality gate runs. The gate checks
source coverage and quality evidence. Airflow then checks source freshness
before running dbt models and tests. A successful CRM poll can leave the
quality timestamp unchanged when no new events arrive.

### Who reads the warehouse

Arrows follow requests from each client to its data source. The two
Streamlit paths use different services and PostgreSQL roles.

```mermaid
flowchart TD
    UI["Streamlit"] -->|Reports| API["FastAPI · hub_status"]
    UI -->|English or German question| AI["Internal analyst · hub_ai_runtime"]
    AI --> Plan["LangGraph selects a catalogue report"]
    Plan -->|Unsupported| Stop["Decline without a database query"]
    Plan -->|Approved| Policy["SQLGlot validates the template"]
    Policy -->|Read-only transaction| Reader["hub_ai_reader"]
    Reader --> M["Gold · monthly_sales and daily_stock"]
    API --> F["Gold · sales, inventory, customer and warehouse"]
    API --> Q["Platform · quality_monitor"]
    BI["Power BI Desktop · hub_powerbi"] --> F
    BI --> M
    BI --> D["Gold · date and product"]
    classDef data fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    classDef stop fill:#fee2e2,stroke:#b91c1c,color:#450a0a
    class M,F,D,Q data
    class Stop stop
```

The [access check](governance.md) verifies four Gold reads for the API,
eight for Power BI, two for the reader and zero direct reads for the
analyst login. The [analyst](ai.md) logs operational metadata to stdout.
The [alert checker](operations.md) combines the API snapshot with Airflow
run status. Optional CRM verification uses a separate read-only query
through the local Docker administrator.

### Verification boundary

The [readiness command](readiness.md) checks an existing local demo. It
does not exercise a fresh installation or open Power BI Desktop. A manual
run can satisfy its pipeline check. Track the clean deployment, benchmark,
recovery rehearsal, scheduled execution and recorded walkthrough separately
against the [release criteria](requirements.md#phase-acceptance).

## Initial decisions

| Decision | Reason and consequence |
|---|---|
| Python 3.12 and a modular application | Keep a common application language across API, ingestion and validation. Airflow and dbt services use independent dependency environments. |
| PostgreSQL 16, four schemas, named Docker volume | Use transactions and constraints across layers. The supported major receives minor updates via the image tag. Capture the tested image digest for a release. |
| FastAPI, Uvicorn, SQLAlchemy 2, Psycopg 3 | Expose typed HTTP and OpenAPI, parameterise DB access and use a bounded connection timeout. |
| Alembic for schemas and platform metadata | A one-shot migration job establishes readiness before the API starts. dbt owns analytical relations. |
| Compose, pytest and GitHub Actions | Run the same service-level checks on the developer machine and a hosted Linux runner. |
| Deterministic tools first | dbt owns metric SQL. Analyst reports use those definitions and the database enforces read permissions. The MVP can answer supported questions without sending records to an external provider. |

Version constraints are in pyproject.toml. They are compatibility ranges. Record resolved package versions and lock the tested environment before release. Reference pages: [PostgreSQL support](https://www.postgresql.org/support/versioning/), [FastAPI](https://pypi.org/project/fastapi/), [SQLAlchemy](https://pypi.org/project/SQLAlchemy/), [Psycopg](https://pypi.org/project/psycopg/), [Alembic](https://pypi.org/project/alembic/), [Uvicorn](https://pypi.org/project/uvicorn/), [pytest](https://pypi.org/project/pytest/), [Compose startup ordering](https://docs.docker.com/compose/how-tos/startup-order/).

## Database foundation

Compose runs Alembic before the API starts. The API checks the migration
revision at readiness. The Power BI Compose override publishes the warehouse
on loopback for desktop reporting.

| Schema | Ownership and contents |
|---|---|
| public | Alembic revision. API checks the expected version before reporting ready. |
| platform | Source registry with unique source name and enumerated kind. Each pipeline run references one source, has a constrained lifecycle and is indexed by source and start time. |
| bronze | Stores original payload, source, timestamp, batch and content identity. |
| silver | Exposes typed staging views for analytical models. |
| gold | Stores dimensions, facts and aggregate reporting tables. |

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
