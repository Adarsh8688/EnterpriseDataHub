"""Read-only warehouse connectivity check for the LocalExecutor scheduler."""
from datetime import datetime, timedelta, timezone

from airflow.sdk import dag, task


@dag(
    dag_id="edh_warehouse_check",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=5),
    tags=["EnterpriseDataHub", "connectivity"],
)
def warehouse_check() -> None:
    @task(do_xcom_push=False)
    def check_access() -> None:
        from pathlib import Path

        import psycopg

        with psycopg.connect(
            host="edh-warehouse", dbname="enterprisehub", user="hub_status",
            password=Path("/run/secrets/warehouse_status").read_text().strip(),
            connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=5000",
        ) as conn:
            identity = conn.execute("""
                SELECT current_database(), current_user, current_setting('transaction_read_only'),
                       has_table_privilege('platform.quality_results','SELECT'),
                       has_table_privilege('platform.quality_monitor','UPDATE'),
                       has_schema_privilege('bronze','USAGE')
            """).fetchone()
            if identity != ("enterprisehub", "hub_status", "on", False, False, False):
                raise RuntimeError("Unexpected warehouse identity or permissions")
            revision = conn.execute("SELECT version_num FROM public.alembic_version").fetchone()
            if revision != ("0012",):
                raise RuntimeError("Warehouse migration mismatch")
            sources = conn.execute("SELECT source FROM platform.quality_monitor").fetchall()
            expected = {"crm_customers", "erp_sales", "warehouse_inventory"}
            if not expected.issubset({row[0] for row in sources}):
                raise RuntimeError("Missing monitored source")
        print("Read-only warehouse access verified for all three business sources.")

    check_access()


warehouse_check_dag = warehouse_check()
