"""Run dbt in a private working directory and return only verified counts."""
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

COMMANDS = {
    "freshness": (["source", "freshness"], "sources.json"),
    "build": (["build", "--vars", '{"verify_demo": true}'], "run_results.json"),
}


def verify(stage: str, results: list[dict]) -> dict[str, int]:
    statuses = {row["unique_id"]: row["status"] for row in results}
    if not statuses or len(statuses) != len(results):
        raise ValueError("Missing or repeated dbt results")
    if stage == "freshness":
        required = {f"source.enterprise_datahub.source_checks.{feed}_freshness"
                    for feed in ("erp_sales", "crm_customers", "warehouse_inventory")}
        if not required.issubset(statuses) or set(statuses.values()) != {"pass"}:
            raise ValueError("Missing, stale or failed source check")
        return {"sources": len(statuses)}
    if stage != "build":
        raise ValueError("Unknown stage")
    models = [k for k in statuses if k.startswith("model.")]
    tests = [k for k in statuses if k.startswith("test.")]
    if len(models) < 12 or len(tests) < 38 or len(models) + len(tests) != len(results):
        raise ValueError("Unexpected dbt build coverage")
    if "test.enterprise_datahub.check_fixture_totals" not in tests:
        raise ValueError("Missing fixture reconciliation")
    if any(statuses[k] != "success" for k in models) or any(statuses[k] != "pass" for k in tests):
        raise ValueError("Unsuccessful model or test")
    return {"models": len(models), "tests": len(tests)}


def run(stage: str) -> dict[str, int]:
    args, artifact = COMMANDS[stage]
    with TemporaryDirectory() as folder:
        project = Path(folder) / "project"
        shutil.copytree("/opt/airflow/edh-dbt", project,
                        ignore=shutil.ignore_patterns("target", "logs", ".user.yml"))
        env = {
            "HOME": folder,
            "PATH": "/opt/airflow/dbt-venv/bin:/usr/local/bin:/usr/bin:/bin",
            "DBT_PROFILES_DIR": str(project),
            "DBT_SEND_ANONYMOUS_USAGE_STATS": "false",
            "EDH_DBT_HOST": "edh-warehouse",
            "DBT_ENV_SECRET_PASSWORD": Path("/run/secrets/warehouse_dbt").read_text().strip(),
        }
        proc = subprocess.run(["/opt/airflow/dbt-venv/bin/dbt", *args], cwd=project,
                              env=env, timeout=180, capture_output=True)
        if proc.returncode:
            raise RuntimeError(f"dbt {stage} exited with code {proc.returncode}")
        return verify(stage, json.loads((project / "target" / artifact).read_text())["results"])


if __name__ == "__main__":
    try:
        counts = run(sys.argv[1])
    except (ValueError, RuntimeError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
    print(json.dumps(counts))
