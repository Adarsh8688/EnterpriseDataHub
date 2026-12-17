import runpy
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import run_airflow_smoke as smoke

loader = runpy.run_path("airflow/dags/edh_loader.py")


class RecoveryTests(unittest.TestCase):
    def test_temporary_errors(self) -> None:
        for error in (HTTPError("", 503, "", {}, None), URLError(TimeoutError()),
                      ConnectionResetError(), SimpleNamespace(orig=SimpleNamespace(sqlstate="40001"))):
            self.assertTrue(loader["transient"](error))

    def test_permanent_errors(self) -> None:
        for error in (ValueError(), HTTPError("", 401, "", {}, None),
                      SimpleNamespace(orig=SimpleNamespace(sqlstate="28P01")), FileNotFoundError()):
            self.assertFalse(loader["transient"](error))

    def test_exit_codes(self) -> None:
        for failure, code in [(TimeoutError(), 75), (ValueError(), 1), (None, 0)]:
            with patch.object(sys, "argv", ["loader", "enterprise_datahub.sales_csv", "load", "sample"]),                     patch.object(runpy, "run_module", side_effect=failure):
                self.assertEqual(loader["main"](), code)
                self.assertEqual(sys.argv[1:], ["load", "sample"])

    def test_reject_other_modules(self) -> None:
        with patch.object(sys, "argv", ["loader", "unknown"]):
            self.assertEqual(loader["main"](), 2)

    def test_recovery_requires_second_attempt(self) -> None:
        tasks = [{"task_id": "temporary_failure", "try_number": 1, "state": "success"},
                 {"task_id": "confirm_recovery", "try_number": 1, "state": "success"}]
        replies = [{"is_paused": False}, {}, {"state": "success"}, {"task_instances": tasks}]
        with patch.object(smoke, "request", side_effect=replies), patch("builtins.print"):
            with self.assertRaisesRegex(RuntimeError, "Unexpected attempts"):
                smoke.run("test", smoke.DRILL, {t["task_id"] for t in tasks})
