"""Read-only Airflow health and execution report. No DAG is triggered."""
import argparse
import json
from urllib.parse import quote

from run_airflow_smoke import INGEST, login, request

EXPECTED = {"load_sales", "load_inventory", "load_crm", "quality_gate", "dbt_freshness", "dbt_build"}


def report(token: str) -> dict:
    dag = request(INGEST, token)
    if not dag:
        raise RuntimeError("Airflow has not discovered edh_ingest")
    runs = request(INGEST + "/dagRuns?limit=1&order_by=-run_after", token)["dag_runs"]
    latest = runs[0] if runs else {}
    tasks = []
    if latest:
        path = INGEST + "/dagRuns/" + quote(latest["dag_run_id"], safe="") + "/taskInstances"
        tasks = request(path, token)["task_instances"]
    return {
        "paused": dag["is_paused"],
        "schedule": dag["timetable_summary"],
        "periodic": dag["timetable_periodic"],
        "next_run": dag["next_dagrun_run_after"],
        "run_id": latest.get("dag_run_id"),
        "trigger": latest.get("run_type"),
        "state": latest.get("state"),
        "started": latest.get("start_date"),
        "finished": latest.get("end_date"),
        "tasks": [
            {"task": t["task_id"], "state": t["state"], "attempt": t["try_number"],
             "duration_seconds": t.get("duration")}
            for t in sorted(tasks, key=lambda x: x["task_id"])
        ],
    }


def healthy(data: dict, require_daily: bool) -> bool:
    if data["paused"] or data["state"] != "success":
        return False
    if require_daily and not (data["periodic"] and data["next_run"] and data["schedule"] == "0 6 * * *"):
        return False
    tasks = data["tasks"]
    return (len(tasks) == len(EXPECTED) and {t["task"] for t in tasks} == EXPECTED
            and all(t["state"] == "success" for t in tasks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-daily", action="store_true")
    args = parser.parse_args()
    result = report(login())
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if healthy(result, args.require_daily) else 1)
