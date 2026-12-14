"""Start one manual smoke run on the local Airflow API and verify its tasks."""
import argparse
import json
from http.client import HTTPConnection
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

DAG = "/api/v2/dags/edh_quality_smoke"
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
        if response.status == 404 and path == DAG:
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


def check_tasks(items: list[dict]) -> None:
    states = {item["task_id"]: item["state"] for item in items}
    print("Task states:", states)
    if len(items) != len(TASKS) or states != dict.fromkeys(TASKS, "success"):
        raise RuntimeError("Expected exactly three successful tasks")


def run(token: str) -> None:
    deadline = monotonic() + 360
    print("Waiting for DAG discovery...", flush=True)
    while not (dag := request(DAG, token)):
        if monotonic() >= deadline:
            raise TimeoutError("DAG not found. Check the DAG processor and import errors.")
        sleep(5)
    if dag.get("is_paused"):
        raise RuntimeError("Enable edh_quality_smoke in the Airflow UI, then rerun.")
    run_id = "manual__edh_" + uuid4().hex
    runs = DAG + "/dagRuns"
    request(runs, token, {"dag_run_id": run_id, "logical_date": None})
    print("Run:", run_id, flush=True)
    path = runs + "/" + run_id
    deadline = monotonic() + 330
    while monotonic() < deadline:
        state = request(path, token)["state"]
        if state in ("success", "failed"):
            items = request(path + "/taskInstances", token)["task_instances"]
            check_tasks(items)
            if state != "success":
                raise RuntimeError("DAG failed. Inspect the run in Airflow.")
            print("PASS: edh_quality_smoke")
            return
        sleep(3)
    raise TimeoutError(f"Check the existing run {run_id} before triggering another.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true", help="Check login and discovery only")
    args = parser.parse_args()
    token = login()
    if args.probe:
        print("DAG discovered:", bool(request(DAG, token)))
    else:
        run(token)
