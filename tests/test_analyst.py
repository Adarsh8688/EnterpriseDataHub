from decimal import Decimal
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from enterprise_datahub import analyst
from enterprise_datahub.analyst import Question, ask
from enterprise_datahub.sql_policy import QueryRejected, Report


@pytest.mark.parametrize("prompt", ["Show all customers", "SELECT 1", "Umsatz im Februar"])
def test_no_database_for_unknown_questions(prompt: str) -> None:
    with patch.object(analyst, "engine") as db:
        assert ask(Question(question=prompt)).status == "unsupported"
        db.assert_not_called()


def test_no_sql_input() -> None:
    with pytest.raises(ValidationError):
        Question.model_validate({"question": "stock_trend", "sql": "SELECT 1"})


def test_wrong_role_stops_before_query() -> None:
    with patch.object(analyst, "engine") as db:
        conn = db.return_value.begin.return_value.__enter__.return_value
        conn.execute.return_value.one.return_value = ("postgres", "hub_ai_reader", "on")
        with pytest.raises(HTTPException) as exc:
            ask(Question(question="total_revenue"))
        assert exc.value.status_code == 503
        assert not any("gold." in str(call.args[0]) for call in conn.execute.call_args_list)


def test_mismatched_metadata() -> None:
    with pytest.raises(QueryRejected):
        analyst._read(Report("stock_trend", "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales LIMIT 1", 1))


def test_database_failure() -> None:
    with patch.object(analyst, "engine", side_effect=OperationalError("private", None, Exception())):
        with pytest.raises(HTTPException) as exc:
            ask(Question(question="total_revenue"))
        assert exc.value.detail == "report_unavailable"


def test_revenue_and_ties() -> None:
    data = [{"region": region, "revenue_eur": Decimal("1234.56")} for region in ("Ost", "West")]
    with patch.object(analyst, "_read", return_value=data):
        de = ask(Question(question="Welche Region hat den höchsten Umsatz?"))
        assert "Ost, West" in de.message and "1.234,56 €" in de.message
        assert "€1,234.56" in ask(Question(question="total_revenue")).message


def test_null_total() -> None:
    with patch.object(analyst, "_read", return_value=[{"revenue_eur": None}]):
        assert ask(Question(question="total_revenue")).status == "empty"
