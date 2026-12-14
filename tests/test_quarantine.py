"""Run real loaders under savepoints. Discard all synthetic data at teardown."""
import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pytest
from sqlalchemy import Connection, create_engine, text

from enterprise_datahub import crm, inventory, sales_csv
from enterprise_datahub.database import engine
from enterprise_datahub.quality import Result
from test_bad_data import FIXTURES, inventory_bytes


class Sandbox:
    def __init__(self, conn: Connection) -> None:
        self.conn = conn

    @contextmanager
    def begin(self) -> Iterator[Connection]:
        with self.conn.begin_nested():
            yield self.conn


@pytest.fixture
def sandbox() -> Iterator[Sandbox]:
    db = create_engine(engine().url.set(username="hub_ingest", password=os.environ["INGEST_PASSWORD"]))
    try:
        with db.connect() as conn:
            conn.begin()
            yield Sandbox(conn)
    finally:
        db.dispose()


def test_sales_holds_and_replay(sandbox: Sandbox) -> None:
    path = FIXTURES / "sales_invalid.csv"
    first = sales_csv.ingest(sandbox, path)
    assert sales_csv.ingest(sandbox, path)["replayed"]
    conn = sandbox.conn
    args = {"batch": first["batch_id"]}
    assert conn.execute(text("""
        SELECT count(*),sum(failed_count) FROM platform.quality_results WHERE batch_id=:batch
    """), args).one() == (9, 4)
    assert conn.scalar(text("""
        SELECT count(*) FROM bronze.sales_records WHERE batch_id=:batch
    """), args) == 4

    def accepted() -> list[int]:
        return list(conn.scalars(text("""
            SELECT record_number FROM bronze.accepted_sales_records
            WHERE batch_id=:batch ORDER BY record_number
        """), args))

    assert accepted() == [1]
    for code in ("valid_quantity", "valid_unit_price_eur"):
        changed = conn.execute(text("""
            UPDATE platform.quality_quarantine q SET released_at=clock_timestamp()
            FROM platform.quality_scores s WHERE q.result_id=s.result_id
            AND s.batch_id=:batch AND s.code=:code AND q.record_key=2
        """), {**args, "code": code})
        assert changed.rowcount == 1
        if code == "valid_quantity":
            assert accepted() == [1]
    assert accepted() == [1, 2]


def test_inventory_holds(sandbox: Sandbox, tmp_path: Path) -> None:
    path = tmp_path / "qa.xlsx"
    path.write_bytes(inventory_bytes())
    batch = inventory.ingest(sandbox, path)["batch_id"]
    assert list(sandbox.conn.scalars(text("""
        SELECT record_number FROM bronze.accepted_inventory_records WHERE batch_id=:batch
    """), {"batch": batch})) == [1]


def test_crm_holds(sandbox: Sandbox) -> None:
    start = sandbox.conn.scalar(text("SELECT coalesce(max(event_id),0) FROM bronze.crm_events"))
    body = json.loads((FIXTURES / "crm_invalid.json").read_bytes())
    for offset, event in enumerate(body["events"], 1):
        event["event_id"] = start + offset
    with patch.object(crm, "fetch", return_value=json.dumps(body).encode()):
        assert crm.ingest(sandbox, url="https://crm.invalid/customers")["inserted"] == 4
    assert list(sandbox.conn.scalars(text("""
        SELECT event_id FROM bronze.accepted_crm_events WHERE event_id > :start ORDER BY event_id
    """), {"start": start})) == [start + 1, start + 4]


def test_failure_rolls_back_evidence(sandbox: Sandbox) -> None:
    conn = sandbox.conn
    query = text("""
        SELECT (SELECT count(*) FROM platform.ingestion_batches),
               (SELECT count(*) FROM platform.quality_results),
               (SELECT count(*) FROM platform.quality_quarantine)
    """)
    before = conn.execute(query).one()
    report = (Result("valid_quantity", 4, (2,)), Result("missing_rule", 4, ()))
    with patch("enterprise_datahub.quarantine.validate_input", return_value=report):
        with pytest.raises(RuntimeError, match="Unregistered quality rule"):
            sales_csv.ingest(sandbox, FIXTURES / "sales_invalid.csv")
    assert conn.execute(query).one() == before
