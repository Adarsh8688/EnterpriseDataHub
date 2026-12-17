"""Read only the internal reporting API."""
import json
from datetime import date
from decimal import Decimal
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen


def query(start: date | None, end: date | None) -> str:
    if start and end and start > end:
        raise ValueError("Invalid date range")
    values = {"start": start, "end": end}
    return urlencode({k: v.isoformat() for k, v in values.items() if v})


def fetch(route: str, params: str) -> Any:
    with urlopen(f"http://api:8000/analytics/{route}?{params}", timeout=6) as response:
        return json.load(response, parse_float=Decimal)


def money(value: Decimal | str | None) -> str:
    return "—" if value is None else f"€{Decimal(value):,.2f}"


def chart_spec(key: str, field: str, label: str) -> dict[str, Any]:
    """Use ordered ISO dates so only observed snapshots get labels."""
    title = {"snapshot_date": "Snapshot date", "invoice_date": "Invoice date",
             "region": "Region", "product_id": "Product", "warehouse_name": "Warehouse"}[key]
    daily = key.endswith("_date")
    x = {"field": key, "type": "ordinal" if daily else "nominal",
         "title": title, "sort": "ascending" if daily else "-y"}
    y = {"field": field, "type": "quantitative", "title": label}
    return {
        "height": 270,
        "mark": ({"type": "line", "point": True, "color": "#2563EB"} if daily else
                 {"type": "bar", "color": "#0D9488"}),
        "encoding": {
            "x": {**x, "axis": {"labelAngle": -35 if key == "product_id" else 0,
                                "labelOverlap": True}},
            "y": y,
            "tooltip": [{"field": key, "title": title, "type": "nominal"},
                        {**y, "format": ",.2f" if field == "revenue_eur" else ",.0f"}],
        },
    }
