# Local demo readiness

Run from the configured repository after the demo ingestion and dbt build.
Use Python 3.12 and a shell with access to the project Docker engine. Start
Airflow with the daily schedule enabled. The API and Streamlit host ports
default to 18001 and 18501. Override HUB_API_PORT and HUB_DASHBOARD_PORT
in the current shell if needed.

    python -m unittest discover -s scripts -p "test_readiness.py" -v
    python scripts/check_readiness.py

Exit 0 requires all nine probes to pass. Exit 1 means at least one check
failed or was unavailable. The command continues after a failure, prints
UTC time and per-check results, and omits command output and credentials.
It neither rebuilds containers nor runs ingestion. Live chat checks create
normal audit events. The SQL checks use the local database administrator
in read-only transactions. Use only in a trusted local project.

| Probe | What to inspect if it fails |
| --- | --- |
| api_health, warehouse_ready | API host port, /health and /ready |
| streamlit_health | Dashboard port and /_stcore/health |
| airflow_health | python scripts/check_airflow.py LiveTests -v |
| daily_pipeline | python scripts/monitor_pipeline.py --require-daily |
| gold_reconciliation | scripts/verify_gold.sql against demo data |
| access_policy | scripts/verify_governance.sql and docs/governance.md |
| dashboard_and_chat | test_reporting in the running dashboard container |
| operational_alerts | python scripts/check_alerts.py --verify-crm |

For operational_alerts, exit_1 indicates alerts and exit_2 indicates an
unavailable probe. CRM notices alone are allowed. The latest Airflow run
can be manual. This verifies the configured schedule and latest run,
without proving an automatic trigger. This check targets demo totals,
does not inspect Power BI Desktop and does not certify production readiness.
