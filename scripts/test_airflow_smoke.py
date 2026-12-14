import unittest
from unittest.mock import patch

import run_airflow_smoke as smoke


class SmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(patch("builtins.print"))

    def test_missing_skipped_failed_or_duplicate_task(self) -> None:
        good = [{"task_id": k, "state": "success"} for k in sorted(smoke.TASKS)]
        for rows in (good[:-1], good + good[:1],
                     [*good[:-1], {"task_id": "verify", "state": "skipped"}],
                     [*good[:-1], {"task_id": "verify", "state": "failed"}]):
            with self.assertRaises(RuntimeError):
                smoke.check_tasks(rows)

    def test_trigger_once_and_poll_same_run(self) -> None:
        tasks = [{"task_id": k, "state": "success"} for k in smoke.TASKS]
        replies = [{}, {"is_paused": False}, {}, {"state": "running"},
                   {"state": "success"}, {"task_instances": tasks}]
        with patch.object(smoke, "request", side_effect=replies) as api, patch.object(smoke, "sleep"):
            smoke.run("test")
        calls = api.call_args_list
        self.assertEqual(len([c for c in calls if len(c.args) == 3]), 1)
        path = smoke.DAG + "/dagRuns/" + calls[2].args[2]["dag_run_id"]
        self.assertEqual([c.args[0] for c in calls[3:]], [path, path, path + "/taskInstances"])

    def test_preserve_pause(self) -> None:
        with patch.object(smoke, "request", return_value={"is_paused": True}) as api:
            with self.assertRaises(RuntimeError):
                smoke.run("test")
            api.assert_called_once()


if __name__ == "__main__":
    unittest.main()
