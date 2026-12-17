"""Configuration checks without a running PostgreSQL server."""
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from test_warehouse_link import config


class ReportingTests(unittest.TestCase):
    def test_password_generation_preserves_existing_settings(self) -> None:
        with TemporaryDirectory() as folder:
            root = Path(folder)
            script = root / "scripts/configure.py"
            script.parent.mkdir()
            script.write_bytes(Path("scripts/configure.py").read_bytes())
            target = root / ".env"
            target.write_text("HUB_API_PORT=18001")
            for _ in range(2):
                subprocess.run([sys.executable, str(script)], check=True, capture_output=True)
                values = target.read_text().splitlines()
                self.assertIn("HUB_API_PORT=18001", values)
                generated = [v for v in values if v.startswith("POWERBI_PASSWORD=")]
                self.assertEqual(len(generated), 1)
                self.assertEqual(len(generated[0].partition("=")[2]), 64)
                if _ == 0:
                    previous = target.read_bytes()
                else:
                    self.assertTrue(previous == target.read_bytes())

    def test_reporting_port_and_password_scope(self) -> None:
        with patch.dict(os.environ, POWERBI_PORT="15432"):
            base = config("-f", "docker-compose.yml")
            desktop = config("-f", "docker-compose.yml", "-f", "compose.powerbi.yaml")
        self.assertFalse(base["services"]["db"].get("ports"))
        ports = desktop["services"]["db"]["ports"]
        self.assertEqual(len(ports), 1)
        self.assertEqual((ports[0]["host_ip"], str(ports[0]["published"]), ports[0]["target"]),
                         ("127.0.0.1", "15432", 5432))
        for name, service in desktop["services"].items():
            self.assertEqual("POWERBI_PASSWORD" in service.get("environment", {}), name == "migrate")
