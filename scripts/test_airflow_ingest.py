"""Exercise the TaskFlow task bodies locally without starting a warehouse load."""
import json
import runpy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from test_warehouse_link import config


class IngestTests(unittest.TestCase):
    def execute(self, exit_code: int = 0) -> None:
        def task(fn):
            fn.override = lambda task_id: fn
            return fn

        sdk = SimpleNamespace(dag=lambda **kw: lambda fn: fn, task=task)
        result = dict(run_id=1, batch_id=2, rows=12, replayed=True, inserted=0, cursor=80)
        process = SimpleNamespace(returncode=exit_code, stdout=json.dumps(result))
        with patch.dict(sys.modules, {"airflow.sdk": sdk}), patch(
            "subprocess.run", return_value=process
        ) as runner, patch.object(Path, "read_text", return_value="placeholder"):
            runpy.run_path("airflow/dags/edh_ingest.py")
        self.assertEqual(runner.call_count, 3)
        modules = set()
        for call in runner.call_args_list:
            argv = call.args[0]
            modules.add(argv[3])
            self.assertNotIn("placeholder", argv)
            self.assertEqual(set(call.kwargs["env"]), {"DB_HOST", "DB_USER", "DB_PASSWORD", "CRM_URL"})
            self.assertEqual(call.kwargs["env"]["DB_USER"], "hub_ingest")
        self.assertEqual(modules, {"enterprise_datahub." + m for m in ("sales_csv", "inventory", "crm")})

    def test_commands(self) -> None:
        self.execute()

    def test_loader_error(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "sales loader failed"):
            self.execute(1)

    def test_overlay(self) -> None:
        base = config("--profile", "ingestion", "-f", "docker-compose.yml")
        af = config("--env-file", ".env", "--env-file", ".env.airflow",
                    "-f", "compose.airflow.yaml", "-f", "compose.airflow-monitor.yaml",
                    "-f", "compose.airflow-ingest.yaml")
        self.assertTrue(base["networks"]["source-link"]["internal"])
        self.assertEqual(base["networks"]["source-link"]["name"], af["networks"]["source-link"]["name"])
        for name, service in af["services"].items():
            scheduler = name == "airflow-scheduler"
            secrets = {s["source"] for s in service.get("secrets", [])}
            self.assertEqual("warehouse_ingest" in secrets, scheduler)
            self.assertEqual("source-link" in service["networks"], scheduler)
            self.assertNotIn("INGEST_PASSWORD", service["environment"])
            if scheduler:
                self.assertIn("warehouse-monitor", service["networks"])
                self.assertIn("warehouse_status", secrets)
                self.assertTrue(any(v["target"] == "/samples" and v.get("read_only")
                                    for v in service["volumes"]))


if __name__ == "__main__":
    unittest.main()
