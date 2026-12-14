"""Check the merged local Compose definitions and the manual DAG verifier."""
import json
import subprocess
import unittest
from unittest.mock import patch

import run_airflow_smoke as smoke


def config(*args: str) -> dict:
    output = subprocess.check_output(["docker", "compose", *args, "config", "--format", "json"])
    return json.loads(output)


class MonitorTests(unittest.TestCase):
    def test_isolation(self) -> None:
        db = config("-f", "docker-compose.yml")
        af = config("--env-file", ".env", "--env-file", ".env.airflow",
                    "-f", "compose.airflow.yaml", "-f", "compose.airflow-monitor.yaml")
        self.assertTrue(db["networks"]["monitor"]["internal"])
        self.assertEqual(db["networks"]["monitor"]["name"], af["networks"]["warehouse-monitor"]["name"])
        for name, service in db["services"].items():
            self.assertEqual("monitor" in service["networks"], name == "db")
        for name, service in af["services"].items():
            scheduler = name == "airflow-scheduler"
            self.assertEqual("warehouse-monitor" in service["networks"], scheduler)
            secrets = {s["source"] for s in service.get("secrets", [])}
            self.assertEqual("warehouse_status" in secrets, scheduler)
            self.assertFalse({"STATUS_PASSWORD", "WAREHOUSE_PASSWORD", "INGEST_PASSWORD",
                              "DBT_PASSWORD"}.intersection(service["environment"]))

    def test_warehouse_run(self) -> None:
        replies = [{"is_paused": False}, {}, {"state": "success"},
                   {"task_instances": [{"task_id": "check_access", "state": "success"}]}]
        with patch.object(smoke, "request", side_effect=replies) as api, patch("builtins.print"):
            smoke.run("test", smoke.WAREHOUSE, {"check_access"})
        self.assertEqual(api.call_args_list[1].args[0], smoke.WAREHOUSE + "/dagRuns")


if __name__ == "__main__":
    unittest.main()
