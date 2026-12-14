import json
from urllib.request import urlopen

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from enterprise_datahub import quality_api
from enterprise_datahub.database import engine


@pytest.mark.parametrize(("path", "fields"), [
    ("summary", {"quality_results", "checks_performed", "failed_checks",
                 "quality_percentage", "last_checked_at"}),
    ("incidents", {"total_incidents", "open_incidents"}),
    ("quarantine", {"active_holds", "held_records"}),
])
def test_quality_http(path: str, fields: set[str]) -> None:
    with urlopen(f"http://api:8000/quality/{path}", timeout=8) as response:
        rows = json.load(response)
    with engine().connect() as conn:
        expected = conn.execute(text("SELECT * FROM platform.quality_monitor ORDER BY source")).mappings().all()
    assert [r["source"] for r in rows] == [r["source"] for r in expected]
    assert len(rows) >= 3
    for row, stored in zip(rows, expected, strict=True):
        assert set(row) == fields | {"source"}
        for field in fields - {"quality_percentage", "last_checked_at"}:
            assert row[field] == stored[field]
        if path == "summary":
            checks = row["checks_performed"]
            if checks:
                assert row["quality_percentage"] == pytest.approx(
                    100 * (checks - row["failed_checks"]) / checks, abs=0.00501
                )
            else:
                assert row["quality_percentage"] is None
            assert (row["last_checked_at"] is None) == (row["quality_results"] == 0)


def test_monitor_permissions() -> None:
    with engine().connect() as conn:
        assert not conn.scalar(text("SELECT has_table_privilege('platform.quality_monitor','UPDATE')"))
        for table in ("quality_results", "quality_quarantine", "quality_incidents", "quality_scores"):
            assert not conn.scalar(text("SELECT has_table_privilege(:name,'SELECT')"),
                                   {"name": f"platform.{table}"})


def test_monitor_outage(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable() -> None:
        raise OperationalError("private connection details", None, Exception())

    monkeypatch.setattr(quality_api, "engine", unavailable)
    with pytest.raises(HTTPException) as failure:
        quality_api.summary()
    assert failure.value.status_code == 503
    assert failure.value.detail == {"code": "warehouse_unavailable"}
