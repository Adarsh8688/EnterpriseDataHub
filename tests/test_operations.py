import json
from datetime import datetime, timezone
from unittest.mock import patch
from urllib.request import urlopen

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError

from enterprise_datahub import operations as ops
from enterprise_datahub.api import app


def sample():
    return [ops.Source(source=name, checks_performed=10, failed_checks=1,
                       last_checked_at=datetime.now(timezone.utc), open_incidents=0,
                       active_holds=0, held_records=0) for name in ops.EXPECTED]


def test_historical_failures():
    result = ops.summarize(sample())
    assert result.status == "clear"
    assert (result.checks_performed, result.failed_checks) == (30, 3)


def test_empty():
    result = ops.summarize([])
    assert result.status == "incomplete" and result.missing_sources == list(ops.EXPECTED)


def test_unchecked():
    rows = sample()
    rows[0].last_checked_at = None
    rows[1].checks_performed = 0
    rows[1].failed_checks = 0
    result = ops.summarize(rows)
    assert result.status == "incomplete" and result.unchecked_sources == list(ops.EXPECTED[:2])


@pytest.mark.parametrize("field", ["active_holds", "open_incidents"])
def test_active_issue(field):
    rows = sample()[:2]
    setattr(rows[0], field, 2)
    result = ops.summarize(rows)
    assert result.status == "attention" and getattr(result, field) == 2
    assert result.missing_sources == ["warehouse_inventory"]


def test_endpoint():
    with patch.object(ops, "engine") as db:
        conn = db.return_value.connect.return_value.__enter__.return_value
        conn.execute.return_value.mappings.return_value = [s.model_dump() for s in sample()]
        assert ops.summary().status == "clear"
        conn.execute.assert_called_once()
    assert set(app.openapi()["paths"]["/operations/summary"]) == {"get"}


def test_outage():
    with patch.object(ops, "engine", side_effect=SQLAlchemyError("private")):
        with pytest.raises(HTTPException) as exc:
            ops.summary()
    assert exc.value.status_code == 503
    assert exc.value.detail == {"code": "warehouse_unavailable"}


def test_live_snapshot():
    with urlopen("http://api:8000/operations/summary", timeout=8) as response:
        result = ops.Snapshot.model_validate(json.load(response))
    for field in ("checks_performed", "failed_checks", "open_incidents", "active_holds", "held_records"):
        assert getattr(result, field) == sum(getattr(row, field) for row in result.sources)
    assert result.status == ops.summarize(result.sources).status
