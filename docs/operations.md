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

## Local alerts

Run python scripts/check_alerts.py --max-age-hours 30 from the repository root.
The local API port defaults to 18001 and respects HUB_API_PORT. Airflow uses
the existing operator configuration. The default allows six hours beyond a
daily interval. Exit 0 means no alerts, 1 means alerts, 2 means at least one
probe could not be evaluated. Read both arrays even after a partial outage.

This is an on-demand check, without external delivery. Airflow checks the
latest run (including manual runs) and the configured daily schedule.
An active run does not establish a recent successful completion. Quality
timestamps measure checks, not source availability. Incremental CRM polls
with no events may succeed without checking a page. Compare source run and
check times with scripts/source_activity.sql in psql. A successful poll
does not prove that upstream data is current.

### Optional CRM verification

Use python scripts/check_alerts.py --max-age-hours 30 --verify-crm for the local
Compose deployment. Only an old CRM check triggers an extra read-only query via
the local Docker database administrator. Use only with a trusted checkout and
the matching API and database. No application role gets additional grants.

A notice replaces this alert only if the latest poll succeeded within the
window, owns no new event-bearing pages, and all stored event-bearing pages
have six version 1 checks covering their events. This verifies coverage, not
upstream freshness. The old check age stays visible. Missing evidence retains
the alert. A failed query also marks the probe unavailable. Other alerts remain.
