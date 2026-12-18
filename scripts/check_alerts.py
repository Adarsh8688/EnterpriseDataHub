"""Read-only local operational alerts. No DAG triggers or outbound notifications."""
import argparse
import json
import os
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import urlopen

from monitor_pipeline import healthy, login, report


def operations():
    port = int(os.getenv("HUB_API_PORT", "18001"))
    with urlopen(f"http://127.0.0.1:{port}/operations/summary", timeout=8) as response:
        return json.load(response)


def age(value, now):
    return (now - datetime.fromisoformat(value.replace("Z", "+00:00"))).total_seconds() / 3600


def quality(data, now, hours):
    alerts = []
    for key in ("missing_sources", "unchecked_sources"):
        alerts.extend({"code": key, "source": source} for source in data[key])
    for row in data["sources"]:
        source = row["source"]
        for key in ("open_incidents", "active_holds"):
            if row[key]:
                alerts.append({"code": key, "source": source, "count": row[key]})
        if row["last_checked_at"]:
            elapsed = age(row["last_checked_at"], now)
            if elapsed > hours or elapsed < -0.1:
                alerts.append({"code": "old_quality_check" if elapsed > hours else "future_check",
                               "source": source, "age_hours": round(elapsed, 2)})
    return alerts


def pipeline(data, now, hours):
    alerts = []
    if data["paused"] or not data["periodic"] or not data["next_run"] or data["schedule"] != "0 6 * * *":
        alerts.append({"code": "daily_schedule_inactive"})
    state = data["state"]
    if state in ("running", "queued"):
        if not data["started"] or age(data["started"], now) > hours:
            alerts.append({"code": "run_pending_too_long" if data["started"] else "start_time_unknown"})
    elif state != "success":
        alerts.append({"code": "run_failed" if state else "no_run", "state": state,
                       "tasks": [t["task"] for t in data["tasks"] if t["state"] == "failed"]})
    else:
        if not healthy({**data, "paused": False}, False):
            alerts.append({"code": "task_set_incomplete"})
        if not data["finished"] or age(data["finished"], now) > hours:
            alerts.append({"code": "run_completion_stale"})
    return alerts


def crm_coverage():
    script = Path(__file__).with_name("crm_coverage.sql").resolve()
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", "db", "psql", "-X", "-qAt",
         "-v", "ON_ERROR_STOP=1", "-U", "postgres", "-d", "enterprisehub"],
        input=script.read_bytes(), cwd=script.parents[1], capture_output=True,
        check=True, timeout=15,
    )
    return json.loads(result.stdout or b"null")


def verified(data, now, hours):
    return bool(data and data["status"] == "succeeded" and data["finished"]
                and 0 <= age(data["finished"], now) <= hours and data["pages"] > 0
                and data["incomplete"] == 0 and data["new_pages"] == 0)


def check(hours, verify_crm=False):
    alerts, unavailable = [], []
    for name, read, evaluate in (("operations", operations, quality),
                                  ("airflow", lambda: report(login()), pipeline)):
        try:
            data = read()
            alerts.extend(evaluate(data, datetime.now(timezone.utc), hours))
        except Exception:
            # Keep the second probe working and omit credentials and response bodies.
            unavailable.append(name)
    notices = []
    for alert in list(alerts):
        if (verify_crm and alert["code"] == "old_quality_check"
                and alert["source"] == "crm_customers"):
            try:
                evidence = crm_coverage()
                if verified(evidence, datetime.now(timezone.utc), hours):
                    notices.append({**alert, "code": "crm_poll_current_checks_unchanged",
                                    "evidence": evidence})
                    alerts.remove(alert)
                else:
                    alert["evidence"] = evidence
            except Exception:
                unavailable.append("crm_coverage")
    print(json.dumps({"max_age_hours": hours, "notices": notices, "alerts": alerts, "unavailable": unavailable}, indent=2))
    return 2 if unavailable else int(bool(alerts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-age-hours", type=int, default=30)
    parser.add_argument("--verify-crm", action="store_true", help="Check local Docker CRM evidence")
    args = parser.parse_args()
    if args.max_age_hours < 1:
        parser.error("max age must be positive")
    raise SystemExit(check(args.max_age_hours, args.verify_crm))
