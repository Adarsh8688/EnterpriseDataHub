# EnterpriseDataHub

[![Foundation](https://github.com/Adarsh8688/EnterpriseDataHub/actions/workflows/foundation.yml/badge.svg)](https://github.com/Adarsh8688/EnterpriseDataHub/actions/workflows/foundation.yml)
[![Airflow acceptance](https://github.com/Adarsh8688/EnterpriseDataHub/actions/workflows/airflow.yml/badge.svg)](https://github.com/Adarsh8688/EnterpriseDataHub/actions/workflows/airflow.yml)

**Which region generated the most revenue, and how much stock is available?**
EnterpriseDataHub answers both questions for a simulated German distributor.
It combines ERP invoice lines, paginated CRM events and warehouse spreadsheets
in PostgreSQL. Power BI, Streamlit and a bilingual SQL analyst use the same
dbt reporting tables.

[Architecture diagrams](docs/architecture.md) · [Run the demo](#run-the-demo) · [Data quality](docs/quality.md) · [AI analyst](docs/ai.md) · [Readiness checks](docs/readiness.md) | [Sales benchmark](docs/benchmark.md)

<!-- edh-start -->
## Dashboard gallery

![Power BI - Executive overview](docs/screenshots/powerbi-overview.png)

<details>
<summary>View more screenshots</summary>

![Power BI - Sales performance](docs/screenshots/powerbi-sales.png)

![Power BI - Inventory and warehouse analytics](docs/screenshots/powerbi-inventory.png)

![Streamlit - Executive overview](docs/screenshots/streamlit-overview.png)

![Streamlit - Daily revenue and available stock over time](docs/screenshots/streamlit-trends.png)

![Streamlit - Sales performance and customer metrics](docs/screenshots/streamlit-sales.png)

![Streamlit - Revenue by region and top products](docs/screenshots/streamlit-rankings.png)

![Streamlit - Stock levels in Berlin and Hamburg](docs/screenshots/streamlit-inventory.png)

![Ask DataHub AI - Total revenue in English](docs/screenshots/analyst-en.png)

![Ask DataHub AI - Regional ranking in German and language options](docs/screenshots/analyst.png)

![Airflow - Successful edh_ingest run with six tasks](docs/screenshots/airflow.png)

</details>

<!-- edh-end -->

## Explore the demo

The sample covers four sales days and two stock snapshots in January 2026.
These are reproducible fixture values, not results from a live business.

| Report | What to check | Expected result |
| --- | --- | ---: |
| Executive overview | Revenue across four invoices | €24,905.36 |
| Sales performance | West, the highest-revenue region | €11,082.88 |
| Inventory | Available across Berlin and Hamburg on 1 January | 3,446 units |
| Inventory | Available across both warehouses on 2 January | 2,620 units |

Available stock fell by **826 units**. On 2 January the warehouses held
5,768 units, of which 3,148 were reserved. The inventory report uses the
latest snapshot in the selected range. Summing both days would double-count
stock carried over from one day to the next.

Try **Welche Region hat den höchsten Umsatz?** in **Ask DataHub AI**.
It should rank West first. Then try **Show customer emails**. The analyst
should decline the request without running a database query.

## How the platform works

```mermaid
flowchart TD
    A["ERP CSV · CRM REST API · Warehouse Excel"] --> B["Airflow · three Python loaders"]
    B --> C["Bronze · source records"]
    C --> D["Validation and quarantine"]
    D -->|Quality gate passes| E["dbt freshness, Silver staging and tests"]
    E --> F["Gold · sales and inventory"]
    F --> G["Power BI Desktop"]
    F --> H["FastAPI"]
    F --> I["Restricted analyst · two aggregate tables"]
    H --> J["Streamlit reports"]
    I --> K["English and German chat"]
```

- **Ingestion and recovery.** Python loaders preserve original inputs, track runs and handle replays. The [Airflow workflow](docs/airflow.md) runs three loads before the quality gate, dbt freshness check and build.
- **Analytics engineering.** Four dimensions, two facts and two aggregate tables separate sales transactions from inventory snapshots. [Gold reconciliation](scripts/verify_gold.sql) checks the demo totals.
- **Governed reporting.** [Power BI](docs/powerbi.md) reads eight Gold tables. [Streamlit](docs/streamlit.md) calls internal HTTP services. The [access check](docs/governance.md) verifies database permissions after the build.
- **Bilingual analyst.** LangGraph routes questions to five reviewed reports. SQLGlot validates the SQL before a read-only query runs. The [50-question evaluation](tests/test_ai_evaluation.py) checks known phrasing and refusals. It does not measure accuracy on unseen questions.
- **Operations.** [Monitoring](docs/operations.md) separates active incidents from historical failures and distinguishes an unchanged CRM poll from missing quality evidence.

## Sales query performance

In a [local PostgreSQL 16.15 simulation](docs/benchmark.md), grouping
120,000 synthetic invoice lines by month and region took **84.065 ms
at the median** and **113.944 ms at p95** over 30 measured queries.
All 90 queries across three dataset sizes matched independent Python totals.
The timings cover the database query, excluding ingestion and dashboard rendering.

## Run the demo

Use a fresh checkout, Python 3.12 and Docker Compose v2 with Linux containers.
Run the following PowerShell blocks from the repository root in one session.
The first build downloads images and dependencies. Keep this demo on localhost.

### 1. Start the warehouse and API

```powershell
python scripts/configure.py
$env:HUB_API_PORT = '18001'
$dash = @('compose','-f','docker-compose.yml','-f','compose.powerbi.yaml','-f','compose.streamlit.yaml')
docker @dash --profile ingestion up -d --build --wait --wait-timeout 300 api crm-source
Invoke-RestMethod http://127.0.0.1:18001/ready
```

The configuration helper writes missing credentials to the ignored local
`.env` file. Keep credentials out of Git. The Power BI override publishes
PostgreSQL on loopback port 15432 by default.

### 2. Load the sample and build the warehouse

```powershell
docker @dash --profile ingestion run --build --rm sales load /samples/erp_sales.csv
docker @dash --profile ingestion run --build --rm crm
docker @dash --profile ingestion run --build --rm inventory
docker @dash --profile analytics run --build --rm dbt source freshness
docker @dash --profile analytics run --build --rm dbt build --vars '{verify_demo: true}'
```

Check the dbt summary for zero errors before continuing. These commands run
the loaders directly, so you can explore the reports without starting Airflow.

### 3. Open the reports

```powershell
docker @dash up -d --build --wait --wait-timeout 300 analyst dashboard
docker @dash exec -T dashboard python -m unittest -v test_reporting
```

Open [Streamlit](http://127.0.0.1:18501), [API documentation](http://127.0.0.1:18001/docs)
or the [operations summary](http://127.0.0.1:18001/operations/summary).
For Power BI Desktop, follow the [connection and model guide](docs/powerbi.md).

### 4. Verify orchestration and recovery

Follow the [Airflow guide](docs/airflow.md) to configure the isolated stack,
exercise the retry drill and run ingestion. The daily schedule is opt-in at
06:00 Europe/Berlin. Enable it before running the full readiness check.

```powershell
python scripts/monitor_pipeline.py --require-daily
python scripts/check_alerts.py --max-age-hours 30 --verify-crm
python scripts/check_readiness.py
```

The [nine readiness checks](docs/readiness.md) passed on the existing local
demo. The latest run was manual. That result does not establish a successful
timer-triggered run or a fresh installation. See the [release criteria](docs/requirements.md#phase-acceptance)
for the remaining evidence and [earlier development notes](https://github.com/Adarsh8688/EnterpriseDataHub/blob/3af9b318970dd5dad2d85e6a162d42cade7b18df/README.md)
for individual loader and replay commands.

See [deployment and recovery checks](docs/release-checks.md) for the CI runs,
retry criteria and steps to investigate a failed daily load.

[Follow the four-minute portfolio walkthrough](docs/walkthrough.md) to trace sales
and inventory from ingestion to a bilingual report and check the results.
