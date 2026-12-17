"""Read-only checks for two consecutive edh_ingest runs on the demo feeds."""
import argparse
import json
from urllib.parse import quote
from urllib.request import urlopen

from monitor_pipeline import EXPECTED, healthy, report
from run_airflow_smoke import INGEST, check_tasks, login, request


def evidence(token: str, run_id: str) -> dict:
    path = INGEST + "/dagRuns/" + quote(run_id, safe="") + "/taskInstances"
    check_tasks(request(path, token)["task_instances"], EXPECTED)
    return {key: request(f"{path}/{key}/xcomEntries/return_value", token)["value"]
            for key in sorted(EXPECTED)}


def verify_pair(first: dict, second: dict) -> None:
    for data in (first, second):
        if data["quality_gate"] is not True or data["dbt_freshness"]["sources"] != 3:
            raise ValueError("Quality or freshness evidence missing")
        if data["dbt_build"]["models"] < 12 or data["dbt_build"]["tests"] < 38:
            raise ValueError("Insufficient dbt coverage")
        if data["load_crm"]["cursor"] != 80:
            raise ValueError("Unexpected demo CRM cursor")
    for task in ("load_crm", "load_sales", "load_inventory"):
        if first[task]["run_id"] == second[task]["run_id"]:
            raise ValueError(f"{task} reused an ingestion run")
    for task, count in (("load_sales", 12), ("load_inventory", 96)):
        a, b = first[task], second[task]
        if (a["rows"], b["rows"]) != (count, count) or a["batch_id"] != b["batch_id"] or b["replayed"] is not True:
            raise ValueError(f"{task} replay mismatch")
    if second["load_crm"]["inserted"] != 0:
        raise ValueError("Replay inserted CRM events")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=58001)
    parser.add_argument("--require-daily", action="store_true")
    args = parser.parse_args()
    token = login()
    if request("/api/v2/importErrors", token)["total_entries"]:
        raise RuntimeError("Airflow DAG import errors detected")
    latest = report(token)
    if not healthy(latest, args.require_daily):
        raise RuntimeError("Latest run or schedule failed verification")
    runs = request(INGEST + "/dagRuns?limit=2&order_by=-run_after", token)["dag_runs"]
    if len(runs) != 2 or any(r["state"] != "success" for r in runs) or runs[0]["dag_run_id"] != latest["run_id"]:
        raise RuntimeError("Expected two consecutive completed, successful ingestion runs")
    first, second = [evidence(token, r["dag_run_id"]) for r in reversed(runs)]
    verify_pair(first, second)

    def get(path: str):
        with urlopen(f"http://127.0.0.1:{args.port}/{path}", timeout=10) as response:
            return json.load(response)

    if get("ready") != {"status": "ready", "revision": "0010"}:
        raise RuntimeError("Unexpected warehouse readiness")
    feeds = {"erp_sales", "crm_customers", "warehouse_inventory"}
    for endpoint, field in (("summary", "failed_checks"), ("incidents", "open_incidents"),
                            ("quarantine", "active_holds")):
        rows = get("quality/" + endpoint)
        if {r["source"] for r in rows} != feeds or any(r[field] != 0 for r in rows):
            raise RuntimeError(f"Unexpected clean-demo metrics at {endpoint}")
        if endpoint == "summary" and any(r["checks_performed"] <= 0 for r in rows):
            raise RuntimeError("Missing validation evidence")
    print(json.dumps({"runs": [r["dag_run_id"] for r in reversed(runs)],
                      "dbt": second["dbt_build"], "freshness": second["dbt_freshness"],
                      "latest_trigger": latest["trigger"], "next_run": latest["next_run"]}, indent=2))
    print("PASS: demo replay, quality API and dbt evidence")


if __name__ == "__main__":
    main()
