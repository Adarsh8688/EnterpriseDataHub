"""Synthetic input contracts. No database connection or live HTTP calls."""
import json
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from openpyxl import Workbook

from enterprise_datahub import inventory, sales_csv
from enterprise_datahub.quality import validate

FIXTURES = Path(__file__).parent / "fixtures"


def inventory_bytes() -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Inventory"
    sheet.append(inventory.FIELDS)
    for product, on_hand, reserved in (
        ("P-001", 7, 7), ("P-002", 3, 4), ("P-003", -1, 0), ("P-004", 5, -2)
    ):
        sheet.append(("2026-01-01", "WH-QA", product, on_hand, reserved))
    raw = BytesIO()
    book.save(raw)
    stable = BytesIO()
    # Discard volatile Office metadata and fix ZIP timestamps for hash-based replay.
    with ZipFile(raw) as source, ZipFile(stable, "w") as target:
        for name in sorted(source.namelist()):
            data = source.read(name)
            if name == "docProps/core.xml":
                data = b'<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"/>'
            target.writestr(ZipInfo(name), data)
    return stable.getvalue()


def failures(source: str, rows: dict[int, object]) -> dict[str, tuple[int, ...]]:
    assert len(rows) == 4
    results = validate(source, rows)
    assert next(r for r in results if r.code == "payload_object").checked_count == 4
    return {r.code: r.failed_keys for r in results if r.failed_keys}


def test_sales_fixture() -> None:
    data = (FIXTURES / "sales_invalid.csv").read_bytes()
    rows = {r["number"]: json.loads(r["payload"]) for r in sales_csv.records(data)}
    assert failures("erp_sales", rows) == {
        "valid_quantity": (2,), "valid_unit_price_eur": (2,),
        "valid_invoice_date": (3,), "valid_currency": (4,),
    }


def test_crm_fixture() -> None:
    body = json.loads((FIXTURES / "crm_invalid.json").read_bytes())
    assert body["has_more"] is False
    assert [e["event_id"] for e in body["events"]] == [41, 42, 43, 44]
    rows = {e["event_id"]: e for e in body["events"]}
    assert failures("crm_customers", rows) == {
        "valid_customer_id": (42,), "valid_region": (43,), "valid_segment": (43,),
    }


def test_inventory_fixture() -> None:
    rows = {r["number"]: json.loads(r["payload"]) for r in inventory.records(inventory_bytes())}
    assert failures("warehouse_inventory", rows) == {
        "stock_balance": (2,), "valid_on_hand": (3,), "valid_reserved": (4,),
    }
    balance = next(r for r in validate("warehouse_inventory", rows) if r.code == "stock_balance")
    assert balance.checked_count == 2


def test_workbook_replay() -> None:
    assert inventory_bytes() == inventory_bytes()
