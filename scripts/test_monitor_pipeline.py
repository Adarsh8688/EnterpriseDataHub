import os
import runpy
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import monitor_pipeline as monitor
from test_warehouse_link import config


class MonitoringTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = dict(paused=False, state="success", periodic=True, schedule="0 6 * * *",
                         next_run="2026-12-18T05:00:00Z",
                         tasks=[dict(task=k, state="success") for k in monitor.EXPECTED])

    def test_schedule(self) -> None:
        self.assertTrue(monitor.healthy(self.data, True))
        for change in (dict(periodic=False), dict(schedule="0 9 * * *"), dict(next_run=None)):
            self.assertFalse(monitor.healthy(self.data | change, True))
            self.assertTrue(monitor.healthy(self.data | change, False))

    def test_incomplete_or_paused(self) -> None:
        for change in (dict(paused=True), dict(state="failed"), dict(tasks=self.data["tasks"][:-1])):
            self.assertFalse(monitor.healthy(self.data | change, False))
        self.data["tasks"][0]["state"] = "skipped"
        self.assertFalse(monitor.healthy(self.data, False))

    def test_no_history(self) -> None:
        dag = dict(is_paused=False, timetable_summary=None, timetable_periodic=False,
                   next_dagrun_run_after=None)
        with patch.object(monitor, "request", side_effect=[dag, {"dag_runs": []}]):
            self.assertFalse(monitor.healthy(monitor.report("test"), False))

    def test_dag_settings(self) -> None:
        for value, cron in (("true", "0 6 * * *"), ("false", None), ("typo", None)):
            decorator = MagicMock()
            clock = MagicMock()
            sdk = SimpleNamespace(dag=decorator, task=MagicMock())
            with patch.dict(os.environ, EDH_DAILY=value), patch.dict(
                sys.modules, {"airflow.sdk": sdk, "pendulum": clock}
            ):
                runpy.run_path("airflow/dags/edh_ingest.py")
            settings = decorator.call_args.kwargs
            self.assertEqual(settings["schedule"], cron)
            self.assertFalse(settings["catchup"])
            self.assertEqual(settings["max_active_runs"], 1)
            if cron:
                clock.datetime.assert_called_once_with(2026, 1, 1, tz="Europe/Berlin")

    def test_compose(self) -> None:
        with patch.dict(os.environ, EDH_DAILY="true"):
            af = config("--env-file", ".env", "--env-file", ".env.airflow",
                        "-f", "compose.airflow.yaml", "-f", "compose.airflow-monitor.yaml",
                        "-f", "compose.airflow-ingest.yaml")
        for role in ("airflow-processor", "airflow-scheduler"):
            self.assertEqual(af["services"][role]["environment"]["EDH_DAILY"], "true")
