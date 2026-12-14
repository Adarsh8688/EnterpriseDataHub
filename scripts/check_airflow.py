"""Run from the repository root with Python 3.12 and Docker Compose."""
import json
from http.client import HTTPConnection
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from configure_airflow import configure


class ConfigurationTests(unittest.TestCase):
    def test_preserve_keys(self) -> None:
        with TemporaryDirectory() as folder:
            path = Path(folder) / "secrets"
            configure(path)
            before = path.read_bytes()
            configure(path)
            self.assertEqual(path.read_bytes(), before)
            path.write_text("AF_DB_PASSWORD=example")
            with self.assertRaises(ValueError):
                configure(path)

    def test_isolation(self) -> None:
        with TemporaryDirectory() as folder:
            path = Path(folder) / "secrets"
            configure(path)
            config = json.loads(subprocess.check_output([
                "docker", "compose", "--env-file", str(path), "-f", "compose.airflow.yaml",
                "config", "--format", "json",
            ]))
        self.assertEqual(config["name"], "edh-airflow")
        self.assertEqual(set(config["volumes"]), {"metadata-data", "task-logs"})
        for name, service in config["services"].items():
            if name == "airflow-api":
                self.assertEqual(service["ports"][0]["host_ip"], "127.0.0.1")
            else:
                self.assertFalse(service.get("ports"))
            self.assertNotIn("WAREHOUSE_PASSWORD", service.get("environment", {}))
            self.assertNotIn("docker.sock", json.dumps(service))
        self.assertEqual(config["services"]["airflow-init"]["command"], ["db", "migrate"])


class LiveTests(unittest.TestCase):
    def test_operator_access(self) -> None:
        # Fixed loopback connection without redirects, proxies or token logging.
        config = Path(__file__).resolve().parents[1] / ".env.airflow"
        password = next(line.partition("=")[2] for line in config.read_text().splitlines()
                        if line.startswith("AF_UI_PASSWORD="))
        conn = HTTPConnection("127.0.0.1", 58080, timeout=10)
        try:
            conn.request("POST", "/auth/token",
                         json.dumps({"username": "operator", "password": password}),
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            self.assertIn(response.status, (200, 201))
            token = json.loads(response.read())["access_token"]
            conn.request("GET", "/api/v2/dags?limit=1",
                         headers={"Authorization": f"Bearer {token}"})
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertTrue(isinstance(json.loads(response.read()).get("dags"), list))
        finally:
            conn.close()

    def test_heartbeats(self) -> None:
        with urlopen("http://127.0.0.1:58080/api/v2/monitor/health", timeout=10) as response:
            report = json.load(response)
        for component in ("metadatabase", "scheduler", "dag_processor"):
            self.assertEqual(report[component]["status"], "healthy", component)


if __name__ == "__main__":
    unittest.main()
