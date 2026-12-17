"""Start one manual smoke run on the local Airflow API and verify its tasks."""
import argparse
import json
from http.client import HTTPConnection
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

DAG = "/api/v2/dags/edh_quality_smoke"
DRILL = "/api/v2/dags/edh_retry_drill"
INGEST = "/api/v2/dags/edh_ingest"
WAREHOUSE = "/api/v2/dags/edh_warehouse_check"
TASKS = {"sample", "aggregate", "verify"}


def request(path: str, token: str = "", body: dict | None = None) -> dict:
    conn = HTTPConnection("127.0.0.1", 58080, timeout=10)
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        conn.request("GET" if body is None else "POST", path,
                     None if body is None else json.dumps(body), headers)
        response = conn.getresponse()
        if response.status == 404 and path in (DAG, WAREHOUSE, INGEST, DRILL):
            return {}
        if response.status not in (200, 201):
            raise RuntimeError(f"Airflow returned HTTP {response.status} for {path}")
        return json.loads(response.read())
    finally:
        conn.close()


def login() -> str:
    config = Path(__file__).resolve().parents[1] / ".env.airflow"
    password = next(line.partition("=")[2] for line in config.read_text().splitlines()
                    if line.startswith("AF_UI_PASSWORD="))
    return request("/auth/token", body={"username": "operator", "password": password})["access_token"]


def check_tasks(items: list[dict], expected: set[str] = TASKS) -> None:
    states = {item["task_id"]: item["state"] for item in items}
    print("Task states:", states)
    if len(items) != len(expected) or states != dict.fromkeys(expected, "success"):
        raise RuntimeError("Unexpected task list or task failure")


def run(token: str, dag_path: str = DAG, expected: set[str] = TASKS) -> None:
    deadline = monotonic() + 360
    print("Waiting for DAG discovery...", flush=True)
    while not (dag := request(dag_path, token)):
        if monotonic() >= deadline:
            raise TimeoutError("DAG not found. Check the DAG processor and import errors.")
        sleep(5)
    if dag.get("is_paused"):
        raise RuntimeError("Enable the selected DAG in the Airflow UI, then rerun.")
    if dag_path == INGEST:
        while {item["task_id"] for item in request(dag_path + "/tasks", token)["tasks"]} != expected:
            if monotonic() >= deadline:
                raise TimeoutError("Updated ingestion tasks not discovered. Check DAG import errors.")
            sleep(5)
    run_id = "manual__edh_" + uuid4().hex
    runs = dag_path + "/dagRuns"
    request(runs, token, {"dag_run_id": run_id, "logical_date": None})
    print("Run:", run_id, flush=True)
    path = runs + "/" + run_id
    deadline = monotonic() + (750 if dag_path == INGEST else 330)
    while monotonic() < deadline:
        state = request(path, token)["state"]
        if state in ("success", "failed"):
            items = request(path + "/taskInstances", token)["task_instances"]
            check_tasks(items, expected)
            if dag_path == DRILL:
                attempts = {item["task_id"]: item["try_number"] for item in items}
                if attempts != {"temporary_failure": 2, "confirm_recovery": 1}:
                    raise RuntimeError(f"Unexpected attempts: {attempts}")
                print("Verified attempts:", attempts)
            if state != "success":
                raise RuntimeError("DAG failed. Inspect the run in Airflow.")
            print("PASS:", dag_path.split("/")[-1])
            return
        sleep(3)
    raise TimeoutError(f"Check the existing run {run_id} before triggering another.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true", help="Check login and discovery only")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--recovery", action="store_true", help="Run the isolated retry drill")
    mode.add_argument("--ingest", action="store_true", help="Execute all three business loaders")
    mode.add_argument("--warehouse", action="store_true", help="Run the read-only connectivity DAG")
    args = parser.parse_args()
    dag_path, tasks = DAG, TASKS
    if args.recovery:
        dag_path, tasks = DRILL, {"temporary_failure", "confirm_recovery"}
    if args.warehouse:
        dag_path, tasks = WAREHOUSE, {"check_access"}
    if args.ingest:
        dag_path, tasks = INGEST, {"load_sales", "load_inventory", "load_crm", "quality_gate", "dbt_freshness", "dbt_build"}
    token = login()
    if args.probe:
        print("DAG discovered:", bool(request(dag_path, token)))
    else:
        run(token, dag_path, tasks)
