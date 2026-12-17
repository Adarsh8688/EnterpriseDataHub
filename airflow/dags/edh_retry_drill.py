"""Exercise a single real retry without reading or writing business data."""
from datetime import datetime, timedelta, timezone

from airflow.sdk import dag, get_current_context, task


@dag(dag_id="edh_retry_drill", schedule=None, catchup=False, max_active_runs=1,
     start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
     is_paused_upon_creation=False, dagrun_timeout=timedelta(minutes=4),
     tags=["EnterpriseDataHub", "recovery"])
def retry_drill() -> None:
    @task(retries=1, retry_delay=timedelta(seconds=10))
    def temporary_failure() -> int:
        attempt = get_current_context()["ti"].try_number
        if attempt == 1:
            raise ConnectionError("Intentional first-attempt failure for the isolated drill")
        return attempt

    @task(retries=0)
    def confirm_recovery(attempt: int) -> None:
        if attempt != 2:
            raise ValueError("Expected success on the second attempt")

    confirm_recovery(temporary_failure())


recovery_dag = retry_drill()
