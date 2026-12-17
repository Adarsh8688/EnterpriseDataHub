"""Exercise the TaskFlow task bodies locally without starting a warehouse load."""
import json
import runpy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import run_airflow_smoke as smoke
from test_warehouse_link import config


class IngestTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(patch("builtins.print"))

    def execute(self, exit_code: int = 0, *, rows: int = 12, cursor: int = 80, metrics: list | None = None) -> None:
        driver = MagicMock()
        conn = driver.connect.return_value.__enter__.return_value
        conn.execute.return_value.fetchall.return_value = metrics if metrics is not None else [
            ("erp_sales", 9, 0, 0), ("warehouse_inventory", 7, 0, 0), ("crm_customers", 6, 0, 0)
        ]

        def task(fn=None, **options):
            if fn is None:
                return lambda wrapped: task(wrapped)
            fn.override = lambda task_id: fn
            return fn

        sdk = SimpleNamespace(dag=lambda **kw: lambda fn: fn, task=task)
        result = dict(run_id=1, batch_id=2, rows=rows, replayed=True, inserted=0, cursor=cursor)
        process = SimpleNamespace(returncode=exit_code, stdout=json.dumps(result))
        with patch.dict(sys.modules, {"airflow.sdk": sdk, "psycopg": driver,
            "airflow.sdk.exceptions": SimpleNamespace(AirflowFailException=RuntimeError)}), patch(
            "subprocess.run", side_effect=[process, process, process,
                SimpleNamespace(returncode=0, stdout='{"sources":3}'),
                SimpleNamespace(returncode=0, stdout='{"models":12,"tests":38}')]
        ) as runner, patch.object(Path, "read_text", return_value="placeholder"):
            runpy.run_path("airflow/dags/edh_ingest.py")
        self.assertEqual(driver.connect.call_args.kwargs["user"], "hub_status")
        self.assertIn("default_transaction_read_only=on", driver.connect.call_args.kwargs["options"])
        self.assertEqual(runner.call_count, 5)
        self.assertEqual([c.args[0][-1] for c in runner.call_args_list[3:]], ["freshness", "build"])
        for call in runner.call_args_list[3:]:
            self.assertEqual(call.kwargs["env"], {})
        modules = set()
        for call in runner.call_args_list[:3]:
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

    def test_transient_loader_error(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "Retry eligible"):
            self.execute(75)

    def test_missing_source(self) -> None:
        with self.assertRaisesRegex(ValueError, "crm_customers missing"):
            self.execute(metrics=[])

    def test_unhealthy_sources(self) -> None:
        for bad in [(0, 0, 0), (6, 1, 0), (6, 0, 1)]:
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "crm_customers checks="):
                self.execute(metrics=[("erp_sales", 9, 0, 0), ("warehouse_inventory", 7, 0, 0),
                                      ("crm_customers", *bad)])

    def test_empty_file(self) -> None:
        with self.assertRaisesRegex(ValueError, "empty file"):
            self.execute(rows=0)

    def test_empty_initial_crm(self) -> None:
        with self.assertRaisesRegex(ValueError, "initialized CRM"):
            self.execute(cursor=0)

    def test_wait_for_gate(self) -> None:
        expected = {"load_crm", "load_sales", "load_inventory", "quality_gate", "dbt_freshness", "dbt_build"}
        tasks = [{"task_id": k, "state": "success"} for k in expected]
        old = [t for t in tasks if not t["task_id"].startswith("dbt_")]
        replies = [{"is_paused": False}, {"tasks": old}, {"tasks": tasks}, {},
                   {"state": "success"}, {"task_instances": tasks}]
        with patch.object(smoke, "request", side_effect=replies) as api, patch.object(smoke, "sleep"):
            smoke.run("test", smoke.INGEST, expected)
        self.assertEqual(api.call_args_list[3].args[0], smoke.INGEST + "/dagRuns")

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
            self.assertEqual("warehouse_dbt" in secrets, scheduler)
            self.assertNotIn("DBT_PASSWORD", service["environment"])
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
