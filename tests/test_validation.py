import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from enterprise_datahub import crm_fixture, inventory, sales_csv
from enterprise_datahub.database import engine
from enterprise_datahub.quality import validate, validate_input


def test_generated_feeds(tmp_path: Path) -> None:
    sales = tmp_path / "sales.csv"
    stock = tmp_path / "stock.xlsx"
    sales_csv.generate(sales, 12)
    inventory.generate(stock)
    for source, parser, path in (
        ("erp_sales", sales_csv.records, sales),
        ("warehouse_inventory", inventory.records, stock),
    ):
        data = {r["number"]: json.loads(r["payload"]) for r in parser(path.read_bytes())}
        assert data and all(not r.failed_keys for r in validate(source, data))
    events = crm_fixture.page(20, 20, 80)["events"]
    assert all(not r.failed_keys for r in validate("crm_customers", {e["event_id"]: e for e in events}))


def test_sales_errors_keep_original_keys() -> None:
    rows = {17: None, 42: {"quantity": "0", "unit_price_eur": "NaN", "invoice_date": "2026-02-29"},
            99: {"quantity": "2", "unit_price_eur": "0.01", "invoice_date": "2024-02-29"}}
    results = {r.code: r for r in validate("erp_sales", rows)}
    assert results["payload_object"].failed_keys == (17,)
    for code in ("valid_quantity", "valid_unit_price_eur", "valid_invoice_date"):
        assert results[code].checked_count == 2
        assert results[code].failed_keys == (42,)
    assert results["valid_currency"].failed_keys == (42, 99)


def test_stock_balance_and_types() -> None:
    rows = {7: {"on_hand": 2, "reserved": 3}, 12: {"on_hand": True, "reserved": 0},
            19: {"on_hand": 0, "reserved": 0}}
    results = {r.code: r for r in validate("warehouse_inventory", rows)}
    assert results["stock_balance"].failed_keys == (7,)
    assert results["stock_balance"].checked_count == 2
    assert results["valid_on_hand"].failed_keys == (12,)


def test_crm_identity() -> None:
    results = {r.code: r for r in validate("crm_customers", {8: {"event_id": 7, "region": " "}})}
    assert results["event_identity"].failed_keys == (8,)
    assert results["valid_region"].failed_keys == (8,)
    assert all(r.checked_count == 0 for r in validate("crm_customers", {}))
    with pytest.raises(ValueError):
        validate("unknown", {})


def test_database_input_is_scoped() -> None:
    db = create_engine(engine().url.set(username="hub_ingest", password=os.environ["INGEST_PASSWORD"]))
    try:
        with db.connect() as conn:
            batch = conn.scalar(text("""
                WITH run AS (
                    INSERT INTO platform.pipeline_runs(source_id,status)
                    SELECT id,'running' FROM platform.data_sources WHERE name='erp_sales'
                    RETURNING id,source_id
                )
                INSERT INTO platform.ingestion_batches(source_id,run_id,sha256,filename,original_bytes)
                SELECT source_id,id,:digest,'test.csv','' FROM run RETURNING id
            """), {"digest": uuid4().hex * 2})
            conn.execute(text("""
                INSERT INTO bronze.sales_records(batch_id,record_number,payload)
                VALUES (:batch,91,CAST(:payload AS jsonb))
            """), {"batch": batch, "payload": json.dumps({"quantity": "-1"})})
            report = validate_input(conn, "erp_sales", batch)
            assert next(r for r in report if r.code == "valid_quantity").failed_keys == (91,)
            with pytest.raises(ValueError):
                validate_input(conn, "warehouse_inventory", batch)
    finally:
        db.dispose()
