import copy
import unittest

from verify_phase4 import verify_pair


class AcceptanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.first = {
            "load_sales": dict(run_id=1, rows=12, batch_id=1, replayed=False),
            "load_inventory": dict(run_id=2, rows=96, batch_id=2, replayed=False),
            "load_crm": dict(run_id=3, inserted=80, cursor=80),
            "quality_gate": True, "dbt_freshness": {"sources": 3},
            "dbt_build": {"models": 12, "tests": 38},
        }
        self.second = copy.deepcopy(self.first)
        for key in ("load_crm", "load_sales", "load_inventory"):
            self.second[key]["run_id"] += 3
        self.second["load_sales"]["replayed"] = self.second["load_inventory"]["replayed"] = True
        self.second["load_crm"]["inserted"] = 0

    def test_replay(self) -> None:
        verify_pair(self.first, self.second)

    def test_invalid_evidence(self) -> None:
        for task, key, value in (("load_sales", "batch_id", 9), ("load_inventory", "rows", 95),
                                 ("load_crm", "inserted", 1), ("load_crm", "run_id", 3),
                                 ("dbt_build", "tests", 37), ("dbt_freshness", "sources", 2)):
            with self.subTest(task=task, key=key), self.assertRaises(ValueError):
                invalid = copy.deepcopy(self.second)
                invalid[task][key] = value
                verify_pair(self.first, invalid)
