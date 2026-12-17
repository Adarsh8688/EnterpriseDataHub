"""Run only fixed, trusted source loaders. Never forward the Airflow environment."""
import os
from datetime import datetime, timedelta, timezone

from airflow.sdk import dag, task


DAILY = os.environ.get("EDH_DAILY", "false").strip().lower() == "true"
START = datetime(2026, 1, 1, tzinfo=timezone.utc)
if DAILY:
    import pendulum

    START = pendulum.datetime(2026, 1, 1, tz="Europe/Berlin")


@dag(
    dag_id="edh_ingest",
    schedule="0 6 * * *" if DAILY else None,
    start_date=START,
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=12),
    tags=["EnterpriseDataHub", "ingestion"],
)
def ingestion() -> None:
    @task(retries=2, retry_delay=timedelta(seconds=30), retry_exponential_backoff=True,
          max_retry_delay=timedelta(minutes=2))
    def load(source: str) -> dict:
        import json
        import subprocess
        from pathlib import Path

        from airflow.sdk.exceptions import AirflowFailException

        commands = {
            "sales": ["sales_csv", "load", "/samples/erp_sales.csv"],
            "inventory": ["inventory"],
            "crm": ["crm"],
        }
        module, *args = commands[source]
        env = {
            "DB_HOST": "edh-warehouse",
            "DB_USER": "hub_ingest",
            "DB_PASSWORD": Path("/run/secrets/warehouse_ingest").read_text().strip(),
            "CRM_URL": "http://edh-crm:8080/customers",
        }
        try:
            process = subprocess.run(
                ["/opt/airflow/edh-venv/bin/python", "-I", "/opt/airflow/dags/edh_loader.py",
                 f"enterprise_datahub.{module}", *args],
                env=env, capture_output=True, text=True, timeout=180, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise AirflowFailException("Loader launch or timeout failure. Inspect run history.") from error
        if process.returncode == 75:
            raise RuntimeError(f"Temporary {source} failure. Retry eligible.")
        if process.returncode:
            raise AirflowFailException(f"{source} loader failed (exit {process.returncode}). Check pipeline_runs.")
        result = json.loads(process.stdout)
        fields = ("run_id", "inserted", "cursor") if source == "crm" else (
            "run_id", "batch_id", "rows", "replayed"
        )
        return {key: result[key] for key in fields}

    @task(retries=0)
    def quality_gate(sales: dict, inventory: dict, crm: dict) -> bool:
        from pathlib import Path

        import psycopg

        if sales["rows"] <= 0 or inventory["rows"] <= 0:
            raise ValueError("Quality gate blocked an empty file")
        if crm["inserted"] < 0 or crm["cursor"] <= 0:
            raise ValueError("Quality gate requires an initialized CRM feed")
        with psycopg.connect(
            host="edh-warehouse", dbname="enterprisehub", user="hub_status",
            password=Path("/run/secrets/warehouse_status").read_text().strip(),
            connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=5000",
        ) as conn:
            rows = conn.execute("""
                SELECT source, checks_performed, open_incidents, active_holds
                FROM platform.quality_monitor
            """).fetchall()
        metrics = {source: (checks, incidents, holds) for source, checks, incidents, holds in rows}
        problems = []
        for source in ("erp_sales", "warehouse_inventory", "crm_customers"):
            if source not in metrics:
                problems.append(f"{source} missing")
                continue
            checks, incidents, holds = metrics[source]
            if checks <= 0 or incidents or holds:
                problems.append(f"{source} checks={checks} open={incidents} holds={holds}")
        if problems:
            raise ValueError("Quality gate blocked: " + ", ".join(problems))
        print("All monitored feeds have evidence and no open incidents or active holds.")

        return True

    @task(retries=0)
    def transform(stage: str, upstream: bool | dict) -> dict:
        import json
        import subprocess

        if not upstream or stage not in ("freshness", "build"):
            raise ValueError("Invalid transformation dependency")
        proc = subprocess.run(
            ["/opt/airflow/dbt-venv/bin/python", "-I", "/opt/airflow/dbt_runner.py", stage],
            env={}, capture_output=True, timeout=210, text=True,
        )
        if proc.returncode:
            raise RuntimeError(f"dbt {stage} failed. Check source freshness and dbt tests.")
        counts = json.loads(proc.stdout)
        print(f"Verified dbt {stage}: {counts}")
        return counts

    sales = load.override(task_id="load_sales")("sales")
    inventory = load.override(task_id="load_inventory")("inventory")
    crm = load.override(task_id="load_crm")("crm")
    passed = quality_gate(sales, inventory, crm)
    fresh = transform.override(task_id="dbt_freshness")("freshness", passed)
    transform.override(task_id="dbt_build")("build", fresh)


ingestion_dag = ingestion()
