import json

import pytest
import sqlglot
from sqlglot import exp

from enterprise_datahub.catalogue import CATALOGUE, catalogue_json, resolve
from enterprise_datahub.sql_policy import MAX_ROWS, QueryRejected, _REPORTS, validate_report


def test_exact_policy_coverage() -> None:
    assert len({spec.name for spec in CATALOGUE}) == len(CATALOGUE) == len(_REPORTS)
    assert {spec.name for spec in CATALOGUE} == {name for name, _ in _REPORTS}


@pytest.mark.parametrize("spec", CATALOGUE, ids=lambda item: item.name)
def test_projection_and_grain(spec) -> None:
    report = resolve(spec.name, 3)
    assert report == validate_report(report.sql)
    assert report.limit == 3 and report.name == spec.name
    tree = sqlglot.parse_one(report.sql, read="postgres")
    assert [t.sql() for t in tree.find_all(exp.Table)] == [spec.source]
    assert tree.named_selects == [f.name for f in spec.fields]
    assert spec.grain and spec.question and spec.rule
    if spec.source == "gold.daily_stock":
        assert "snapshot_date" in tree.named_selects
    assert all(f.unit and f.meaning for f in spec.fields)


@pytest.mark.parametrize("limit", [0, -1, 101, True, 1.5, "1"])
def test_invalid_limit(limit: object) -> None:
    with pytest.raises(QueryRejected):
        resolve("stock_trend", limit)


def test_unknown_report() -> None:
    with pytest.raises(QueryRejected):
        resolve("SELECT * FROM gold.fact_sales")


def test_metadata_only() -> None:
    payload = catalogue_json()
    assert json.loads(payload)["max_rows"] == MAX_ROWS
    assert "SELECT " not in payload and "password" not in payload.lower()
    assert resolve("total_revenue").limit == MAX_ROWS
