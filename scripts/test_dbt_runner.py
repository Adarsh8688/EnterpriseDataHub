"""Exercise the same artifact verifier installed in the scheduler image."""
import runpy
import unittest
from pathlib import Path

verify = runpy.run_path(str(Path(__file__).resolve().parents[1] / "airflow/dbt_runner.py"))["verify"]


class ArtifactTests(unittest.TestCase):
    def setUp(self) -> None:
        self.sources = [{"unique_id": f"source.enterprise_datahub.source_checks.{s}_freshness",
                         "status": "pass"} for s in ("erp_sales", "crm_customers", "warehouse_inventory")]
        self.build = [{"unique_id": f"model.demo.{i}", "status": "success"} for i in range(12)]
        self.build.extend({"unique_id": f"test.demo.{i}", "status": "pass"} for i in range(37))
        self.build.append({"unique_id": "test.enterprise_datahub.check_fixture_totals", "status": "pass"})

    def test_baseline(self) -> None:
        self.assertEqual(verify("freshness", self.sources), {"sources": 3})
        self.assertEqual(verify("build", self.build), {"models": 12, "tests": 38})

    def test_stale_or_missing(self) -> None:
        for status in ("warn", "error"):
            self.sources[0]["status"] = status
            with self.assertRaises(ValueError):
                verify("freshness", self.sources)
        with self.assertRaises(ValueError):
            verify("freshness", self.sources[1:])

    def test_omitted_reconciliation(self) -> None:
        self.build[-1]["unique_id"] = "test.demo.unrelated"
        with self.assertRaisesRegex(ValueError, "reconciliation"):
            verify("build", self.build)

    def test_skipped_test(self) -> None:
        self.build[-1]["status"] = "skipped"
        with self.assertRaises(ValueError):
            verify("build", self.build)

    def test_duplicate_result(self) -> None:
        with self.assertRaises(ValueError):
            verify("build", self.build + self.build[:1])
