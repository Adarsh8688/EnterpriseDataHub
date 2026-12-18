# Operational snapshot

GET /operations/summary uses the existing hub_status access to platform.quality_monitor.
This is one query with no new grants. HTTP 503 means the database query was unavailable.
HTTP 200 includes one of the following states.

- attention means open incidents or active holds, even if coverage is incomplete.
- incomplete means a required source is missing or a registered source has no checks or timestamp.
- clear means coverage exists and there are no open incidents or active holds.

Required sources are crm_customers, erp_sales and warehouse_inventory. Totals include
all registered sources. Checks and failures are cumulative. Historical failures alone
do not trigger attention. Held records count distinct affected records per source.
Inspect missing_sources and unchecked_sources even when attention takes priority.

observed_at is the API observation time. last_checked_at is the latest quality
check per source. A clear result does not guarantee recent ingestion or Airflow
success. Use /ready for migration readiness and scripts/monitor_pipeline.py
for orchestration state. No age threshold is enforced.

    Invoke-RestMethod http://127.0.0.1:18001/operations/summary | ConvertTo-Json -Depth 4
