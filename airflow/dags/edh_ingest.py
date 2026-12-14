"""Run only fixed, trusted source loaders. Never forward the Airflow environment."""
from datetime import datetime, timedelta, timezone

from airflow.sdk import dag, task


@dag(
    dag_id="edh_ingest",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=5),
    tags=["EnterpriseDataHub", "ingestion"],
)
def ingestion() -> None:
    @task
    def load(source: str) -> dict:
        import json
        import subprocess
        from pathlib import Path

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
        process = subprocess.run(
            ["/opt/airflow/edh-venv/bin/python", "-I", "-m",
             f"enterprise_datahub.{module}", *args],
            env=env, capture_output=True, text=True, timeout=180, check=False,
        )
        if process.returncode:
            raise RuntimeError(f"{source} loader failed (exit {process.returncode}). Check pipeline_runs.")
        result = json.loads(process.stdout)
        fields = ("run_id", "inserted", "cursor") if source == "crm" else (
            "run_id", "batch_id", "rows", "replayed"
        )
        return {key: result[key] for key in fields}

    for feed in ("sales", "inventory", "crm"):
        load.override(task_id=f"load_{feed}")(feed)


ingestion_dag = ingestion()
