"""Manual TaskFlow smoke test. All data is synthetic and confined to this run."""
from datetime import datetime, timedelta, timezone

from airflow.sdk import dag, task


@dag(
    dag_id="edh_quality_smoke",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    is_paused_upon_creation=False,
    max_active_runs=1,
    dagrun_timeout=timedelta(minutes=5),
    tags=["EnterpriseDataHub", "smoke"],
)
def quality_smoke() -> None:
    @task
    def sample() -> list[dict]:
        return [
            {"batch": 1, "row": 2, "rule": "valid_quantity"},
            {"batch": 1, "row": 2, "rule": "valid_unit_price_eur"},
            {"batch": 2, "row": 2, "rule": "valid_quantity"},
        ]

    @task
    def aggregate(holds: list[dict]) -> dict[str, int]:
        keys = {(item["batch"], item["row"]) for item in holds}
        return {"active_holds": len(holds), "held_records": len(keys)}

    @task
    def verify(metrics: dict[str, int]) -> None:
        if metrics != {"active_holds": 3, "held_records": 2}:
            raise ValueError("Synthetic quarantine counts do not match")
        print("Verified 3 rule holds on 2 distinct synthetic records.")

    verify(aggregate(sample()))


quality_smoke_dag = quality_smoke()
