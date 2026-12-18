import subprocess
import unittest
from unittest.mock import patch

import check_readiness as gate


class Readiness(unittest.TestCase):
    def test_all_pass(self):
        with patch.object(gate, "command", return_value=b'{"alerts":[],"unavailable":[]}'), \
                patch.object(gate, "get", side_effect=[b'{"status":"alive"}', b'{"status":"ready"}', b'ok']):
            result = gate.evaluate(gate.checks())
        self.assertTrue(result["ready"])
        self.assertEqual(len(result["checks"]), 9)

    def test_partial(self):
        def failure():
            raise subprocess.CalledProcessError(2, ["private"], stderr=b"private")
        result = gate.evaluate([("failed", failure), ("later", lambda: True)])
        self.assertFalse(result["ready"])
        self.assertEqual(result["checks"], {"failed": "exit_2", "later": "pass"})
        self.assertNotIn("private", str(result))

    def test_unavailable(self):
        with patch.object(gate, "command", return_value=b'{"alerts":[],"unavailable":["airflow"]}'):
            self.assertFalse(gate.alerts())

    def test_timeout(self):
        with patch.object(gate, "command", side_effect=subprocess.TimeoutExpired("private", 1)):
            self.assertEqual(gate.evaluate([("alerts", gate.alerts)])["checks"]["alerts"], "timeout")

    def test_empty(self):
        self.assertFalse(gate.evaluate([])["ready"])
