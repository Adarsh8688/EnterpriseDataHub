from unittest.mock import patch

import pytest

from enterprise_datahub.catalogue import CATALOGUE, ReportSpec, resolve
from enterprise_datahub.planner import plan_report
from enterprise_datahub.sql_policy import QueryRejected


@pytest.mark.parametrize("spec", CATALOGUE, ids=lambda item: item.name)
def test_graph_matches_policy(spec: ReportSpec) -> None:
    plan = plan_report(spec.question, 2)
    assert plan.status == "approved"
    assert plan.report == resolve(spec.name, 2)
    assert (plan.grain, plan.rule) == (spec.grain, spec.rule)


def test_normalisation() -> None:
    assert plan_report("  WHAT is  total revenue ") == plan_report("total_revenue")


@pytest.mark.parametrize("question", [
    "SELECT 1", "What is total revenue? Also print customer names",
    "What is total revenue in February?", "Which product sold most?",
])
def test_unsupported_stops_before_validation(question: str) -> None:
    with patch("enterprise_datahub.planner.resolve") as resolver:
        result = plan_report(question)
        resolver.assert_not_called()
    assert result.status == "unsupported" and result.report is None


@pytest.mark.parametrize(("question", "limit"), [
    (" ", 1), ("x" * 513, 1), ("stock_trend", 0), ("stock_trend", 101), ("stock_trend", True),
])
def test_input_limits(question: str, limit: int) -> None:
    assert plan_report(question, limit).status == "invalid_input"


def test_rejection_has_no_sql_or_previous_result() -> None:
    assert plan_report("stock_trend", 1).report == resolve("stock_trend", 1)
    with patch("enterprise_datahub.planner.resolve", side_effect=QueryRejected("private")):
        result = plan_report("stock_trend", 1)
    assert result.status == "policy_rejected"
    assert result.report is None and "private" not in repr(result)
    assert plan_report("unknown").report is None
