"""Run explicitly after dbt build against the synthetic portfolio dataset."""
import json
from decimal import Decimal
from typing import Any
from urllib.error import HTTPError
from urllib.request import urlopen

import pytest


def get(path: str) -> Any:
    with urlopen("http://api:8000/analytics/" + path, timeout=8) as response:
        return json.load(response, parse_float=Decimal)


def test_cards() -> None:
    data = get("summary")
    sales = data["sales"]
    assert Decimal(sales["revenue_eur"]) == Decimal("24905.36")
    assert sales["invoices"] == 4 and sales["units_sold"] == 87
    assert Decimal(sales["average_invoice_eur"]) == Decimal("6226.34")
    assert Decimal(sales["average_unit_price_eur"]) == Decimal("286.27")
    stock = get("inventory")
    assert data["inventory"] == stock
    assert stock["snapshot_date"] == "2026-01-02"
    assert (stock["on_hand"], stock["reserved"], stock["available_units"]) == (5768, 3148, 2620)
    assert Decimal(stock["availability_pct"]) == Decimal("45.42")
    assert Decimal(stock["reservation_pct"]) == Decimal("54.58")
    assert len(get("inventory/warehouses")) == stock["warehouses"] == 2


@pytest.mark.parametrize("route", ["sales", "sales/regions", "sales/products"])
def test_sales_totals(route: str) -> None:
    rows = get(route)
    assert sum(Decimal(row["revenue_eur"]) for row in rows) == Decimal("24905.36")
    assert sum(row["units_sold"] for row in rows) == 87


def test_snapshots() -> None:
    assert [row["available_units"] for row in get("inventory/trends")] == [3446, 2620]
    assert sum(row["available_units"] for row in get("inventory/warehouses")) == 2620
    assert get("inventory?end=2026-01-01")["available_units"] == 3446
    empty = get("summary?start=2099-01-01")
    assert empty["inventory"] is None and empty["sales"]["average_invoice_eur"] is None
    with pytest.raises(HTTPError) as exc:
        get("summary?start=2026-01-02&end=2026-01-01")
    assert exc.value.code == 422
