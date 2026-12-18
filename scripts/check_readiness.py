"""Check an already running local EnterpriseDataHub demo without loading data."""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ["docker", "compose", "-f", "docker-compose.yml", "-f", "compose.powerbi.yaml",
           "-f", "compose.streamlit.yaml"]


def get(port, path):
    with urlopen(f"http://127.0.0.1:{int(port)}/{path}", timeout=8) as response:
        return response.read()


def command(args, data=None, timeout=60):
    return subprocess.run(args, cwd=ROOT, input=data, capture_output=True,
                          timeout=timeout, check=True).stdout


def sql(filename):
    command(COMPOSE + ["exec", "-T", "db", "psql", "-X", "-v", "ON_ERROR_STOP=1",
                       "-U", "postgres", "-d", "enterprisehub"],
            (ROOT / "scripts" / filename).read_bytes())
    return True


def alerts():
    result = json.loads(command([sys.executable, "scripts/check_alerts.py", "--verify-crm",
                                 "--max-age-hours", "30"], timeout=100))
    return not result["alerts"] and not result["unavailable"]


def checks():
    api = os.getenv("HUB_API_PORT", "18001")
    ui = os.getenv("HUB_DASHBOARD_PORT", "18501")
    yield "api_health", lambda: json.loads(get(api, "health"))["status"] == "alive"
    yield "warehouse_ready", lambda: json.loads(get(api, "ready"))["status"] == "ready"
    yield "streamlit_health", lambda: get(ui, "_stcore/health").strip() == b"ok"
    yield "airflow_health", lambda: command([sys.executable, "scripts/check_airflow.py", "LiveTests"]) is not None
    yield "daily_pipeline", lambda: command([sys.executable, "scripts/monitor_pipeline.py", "--require-daily"]) is not None
    yield "gold_reconciliation", lambda: sql("verify_gold.sql")
    yield "access_policy", lambda: sql("verify_governance.sql")
    yield "dashboard_and_chat", lambda: command(
        COMPOSE + ["exec", "-T", "dashboard", "python", "-m", "unittest", "test_reporting"],
        timeout=240) is not None
    yield "operational_alerts", alerts


def evaluate(probes):
    results = {}
    for name, probe in probes:
        try:
            status = "pass" if probe() else "unexpected_response"
        except subprocess.CalledProcessError as exc:
            status = f"exit_{exc.returncode}"
        except subprocess.TimeoutExpired:
            status = "timeout"
        except Exception as exc:
            status = type(exc).__name__
        results[name] = status
    return {"observed_at": datetime.now(timezone.utc).isoformat(),
            "ready": bool(results) and all(v == "pass" for v in results.values()),
            "checks": results}


if __name__ == "__main__":
    report = evaluate(checks())
    print(json.dumps(report, indent=2))
    raise SystemExit(0 if report["ready"] else 1)
