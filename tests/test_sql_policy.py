import pytest

from enterprise_datahub.sql_policy import QueryRejected, validate_report


def test_canonical_output() -> None:
    report = validate_report(" select   SUM(revenue_eur) AS revenue_eur\nFROM gold.monthly_sales ")
    assert report.name == "total_revenue"
    assert report.sql == "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales LIMIT 100"
    assert validate_report(report.sql) == report


def test_regional_ranking() -> None:
    report = validate_report("SELECT region, SUM(revenue_eur) AS revenue_eur "
                             "FROM gold.monthly_sales GROUP BY region ORDER BY revenue_eur DESC, region LIMIT 3")
    assert report.name == "regional_revenue"
    assert report.limit == 3 and report.sql.endswith("LIMIT 3")


@pytest.mark.parametrize("query", [
    "", "x" * 1025, "SELECT (", "SELECT * FROM gold.monthly_sales",
    "SELECT region FROM gold.fact_sales", "SELECT customer_id FROM gold.monthly_sales",
    "SELECT SUM(available_units) AS available_units FROM gold.daily_stock",
    "SELECT current_user FROM gold.daily_stock", "DELETE FROM gold.daily_stock",
    "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales LIMIT 101",
    "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales LIMIT 0",
    "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales OFFSET 2",
    "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales; SELECT 1",
    "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales -- report",
    "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales FOR UPDATE",
    "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales JOIN gold.daily_stock ON TRUE",
    "SELECT SUM(revenue_eur) AS revenue_eur FROM gold.monthly_sales UNION SELECT 1",
])
def test_rejection(query: str) -> None:
    with pytest.raises(QueryRejected):
        validate_report(query)
