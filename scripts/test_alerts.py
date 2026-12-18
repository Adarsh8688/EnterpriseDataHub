import io
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import check_alerts as a
from monitor_pipeline import EXPECTED

NOW = datetime.now(timezone.utc)
OLD = (NOW - timedelta(days=5)).isoformat()
DATA = dict(missing_sources=[], unchecked_sources=[], sources=[
    dict(source="crm_customers", last_checked_at=OLD, open_incidents=0, active_holds=0)])
RUN = dict(paused=False, periodic=True, next_run="scheduled", schedule="0 6 * * *",
           state="success", started=NOW.isoformat(), finished=NOW.isoformat(),
           tasks=[dict(task=t, state="success") for t in EXPECTED])


class Alerts(unittest.TestCase):
    def test_check_age(self):
        self.assertEqual(a.quality(DATA, NOW, 30), [
            dict(code="old_quality_check", source="crm_customers", age_hours=120)])
        self.assertFalse(a.quality(DATA, NOW, 120))

    def test_current_issues(self):
        data = dict(DATA, missing_sources=["x"], unchecked_sources=["y"],
                    sources=[dict(DATA["sources"][0], active_holds=2, open_incidents=1)])
        self.assertEqual(len(a.quality(data, NOW, 120)), 4)

    def test_active(self):
        for state in ("success", "running"):
            self.assertFalse(a.pipeline(dict(RUN, state=state), NOW, 30))

    def test_failed(self):
        data = dict(RUN, state="failed", tasks=[dict(task="load_crm", state="failed")])
        self.assertEqual(a.pipeline(data, NOW, 30)[0]["tasks"], ["load_crm"])

    def test_stale(self):
        self.assertEqual(a.pipeline(dict(RUN, finished=OLD), NOW, 30)[0]["code"], "run_completion_stale")

    def test_paused(self):
        self.assertEqual(a.pipeline(dict(RUN, paused=True), NOW, 30)[0]["code"], "daily_schedule_inactive")

    def test_exit_codes(self):
        with patch.object(a, "operations", return_value=DATA), patch.object(a, "login"), \
                patch.object(a, "report", return_value=RUN), redirect_stdout(io.StringIO()):
            self.assertEqual(a.check(30), 1)
            self.assertEqual(a.check(150), 0)

    def test_partial_outage(self):
        with patch.object(a, "operations", return_value=DATA), \
                patch.object(a, "login", side_effect=OSError("private")), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(a.check(30), 2)
        self.assertIn("old_quality_check", out.getvalue())
        self.assertNotIn("private", out.getvalue())


class CrmCoverage(unittest.TestCase):
    evidence = dict(status="succeeded", finished=NOW.isoformat(), pages=4, incomplete=0, new_pages=0)

    def test_strict_conditions(self):
        self.assertTrue(a.verified(self.evidence, NOW, 30))
        for delta in (dict(status="failed"), dict(finished=OLD), dict(pages=0),
                      dict(incomplete=1), dict(new_pages=1), dict(finished=None)):
            with self.subTest(delta=delta):
                self.assertFalse(a.verified(dict(self.evidence, **delta), NOW, 30))
        self.assertFalse(a.verified(None, NOW, 30))

    def test_notice(self):
        with patch.object(a, "operations", return_value=DATA), patch.object(a, "login"), \
                patch.object(a, "report", return_value=RUN), redirect_stdout(io.StringIO()) as out, \
                patch.object(a, "crm_coverage", return_value=self.evidence):
            self.assertEqual(a.check(30, True), 0)
            self.assertIn("crm_poll_current_checks_unchanged", out.getvalue())

    def test_outage_retains_alert(self):
        with patch.object(a, "operations", return_value=DATA), patch.object(a, "login"), \
                patch.object(a, "report", return_value=RUN), redirect_stdout(io.StringIO()) as out, \
                patch.object(a, "crm_coverage", side_effect=RuntimeError("private")):
            self.assertEqual(a.check(30, True), 2)
            self.assertIn("old_quality_check", out.getvalue())
            self.assertNotIn("private", out.getvalue())

    def test_other_failures_remain(self):
        with patch.object(a, "operations", return_value=DATA), patch.object(a, "login"), \
                patch.object(a, "report", return_value=dict(RUN, state="failed")), \
                patch.object(a, "crm_coverage", return_value=self.evidence), redirect_stdout(io.StringIO()):
            self.assertEqual(a.check(30, True), 1)
