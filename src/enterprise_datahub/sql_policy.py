"""Compile one proposed report to reviewed SQL. This module never executes SQL."""
import re
from dataclasses import dataclass

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

MAX_ROWS = 100
_REPORTS = (
    ("total_revenue", "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales"),
    ("regional_revenue", "SELECT region, SUM(revenue_eur) AS revenue_eur "
     "FROM gold.monthly_sales GROUP BY region ORDER BY revenue_eur DESC, region"),
    ("monthly_sales", "SELECT month_start, region, invoices, units_sold, revenue_eur "
     "FROM gold.monthly_sales ORDER BY month_start DESC, region"),
    ("warehouse_stock", "SELECT snapshot_date, warehouse_name, on_hand, reserved, "
     "available_units, out_of_stock_products FROM gold.daily_stock "
     "ORDER BY snapshot_date DESC, warehouse_name"),
    ("stock_trend", "SELECT snapshot_date, SUM(available_units) AS available_units "
     "FROM gold.daily_stock GROUP BY snapshot_date ORDER BY snapshot_date DESC"),
)


class QueryRejected(ValueError):
    """The input does not match an approved report."""


@dataclass(frozen=True, slots=True)
class Report:
    name: str
    sql: str
    limit: int


def _parse(sql: str) -> exp.Select:
    try:
        expressions = sqlglot.parse(sql, read="postgres")
    except (SqlglotError, RecursionError, ValueError) as exc:
        raise QueryRejected("Invalid report syntax") from exc
    if len(expressions) != 1 or type(expressions[0]) is not exp.Select:
        raise QueryRejected("Expected one SELECT")
    return expressions[0]


_APPROVED = tuple((name, sql, _parse(sql)) for name, sql in _REPORTS)


def validate_report(candidate: str) -> Report:
    """Match the entire PostgreSQL syntax tree, then emit only trusted text."""
    if not isinstance(candidate, str) or not 1 <= len(candidate) <= 1024:
        raise QueryRejected("Invalid report size")
    # These reports have no literals, comments, quoted identifiers or nesting.
    if not re.fullmatch(r"[a-zA-Z0-9_.,() \r\n\t]+", candidate) or candidate.count("(") > 1:
        raise QueryRejected("Unsupported report syntax")
    sql = " ".join(candidate.lower().split())
    match = re.search(r" limit ([1-9][0-9]{0,2})$", sql)
    limit = int(match[1]) if match else MAX_ROWS
    if limit > MAX_ROWS:
        raise QueryRejected("Row limit exceeded")
    body = sql[:match.start()] if match else sql
    if not body.startswith("select "):
        raise QueryRejected("Expected one SELECT")
    tree = _parse(body)
    for name, template, approved in _APPROVED:
        if tree == approved and body.split() == template.lower().split():
            return Report(name, f"{template} LIMIT {limit}", limit)
    raise QueryRejected("Unsupported report")


def report_by_name(name: str, limit: int = MAX_ROWS) -> Report:
    """Resolve an exact report identifier and enforce the same SQL policy."""
    if type(limit) is not int or not 1 <= limit <= MAX_ROWS:
        raise QueryRejected("Invalid row limit")
    for key, template in _REPORTS:
        if name == key:
            return validate_report(f"{template} LIMIT {limit}")
    raise QueryRejected("Unknown report")
