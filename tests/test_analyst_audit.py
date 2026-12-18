import asyncio
import json
from datetime import datetime
from unittest.mock import patch
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError

from enterprise_datahub import analyst
from enterprise_datahub.sql_policy import QueryRejected


def event(capsys):
    raw = capsys.readouterr().out
    assert "private" not in raw and "SELECT" not in raw
    record = json.loads(raw)
    assert set(record) == {
        "event", "event_id", "timestamp", "outcome", "report", "row_count", "duration_ms",
    }
    assert record["event"] == "analyst_request"
    assert UUID(record["event_id"]).version == 4
    assert datetime.fromisoformat(record["timestamp"]).tzinfo
    assert record["duration_ms"] >= 0
    return record


@pytest.mark.parametrize("rows,status", [
    ([{"warehouse_name": "private"}], "answered"),
    ([], "empty"),
])
def test_results(capsys, rows, status):
    with patch.object(analyst, "_read", return_value=rows):
        analyst.ask(analyst.Question(question="Zeige den Bestand pro Lager."))
    record = event(capsys)
    assert record["report"] == "warehouse_stock"
    assert record["row_count"] == len(rows)
    assert record["outcome"] == status


@pytest.mark.parametrize("error,outcome", [
    (SQLAlchemyError("private"), "database_error"),
    (QueryRejected("private"), "policy_rejected"),
    (RuntimeError("private"), "error"),
])
def test_failures(capsys, error, outcome):
    with patch.object(analyst, "_read", side_effect=error):
        with pytest.raises(RuntimeError if outcome == "error" else HTTPException):
            analyst.ask(analyst.Question(question="total_revenue"))
    assert event(capsys)["outcome"] == outcome


def test_rejection(capsys):
    with patch.object(analyst, "_read") as read:
        analyst.ask(analyst.Question(question="private customer emails"))
        read.assert_not_called()
    record = event(capsys)
    assert record["outcome"] == "unsupported" and record["report"] is None


def test_invalid(capsys):
    response = asyncio.run(analyst.invalid_request(None, RequestValidationError([], body="private")))
    assert response.status_code == 422 and b"private" not in response.body
    assert event(capsys)["outcome"] == "invalid_input"
