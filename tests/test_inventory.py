import os
from pathlib import Path
from uuid import uuid4

import pytest
from openpyxl import Workbook
from sqlalchemy import create_engine, text

from enterprise_datahub.database import engine
from enterprise_datahub.inventory import generate, ingest, records


def test_inventory_replay(tmp_path: Path):
    path = tmp_path / "stock.xlsx"
    seed = uuid4().int
    generate(path, seed=seed)
    original = path.read_bytes()
    generate(path, seed=seed)
    assert path.read_bytes() == original
    url = engine().url.set(username="hub_ingest", password=os.environ["INGEST_PASSWORD"])
    db = create_engine(url)
    try:
        first = ingest(db, path)
        second = ingest(db, path)
        assert not first["replayed"] and second["replayed"]
        assert first["batch_id"] == second["batch_id"]
        assert first["rows"] == second["rows"] == 96
        with db.connect() as conn:
            keys = conn.scalar(text("""
                SELECT count(DISTINCT (payload->>'snapshot_date', payload->>'warehouse_id',
                                       payload->>'product_id'))
                FROM bronze.inventory_records WHERE batch_id=:batch
            """), {"batch": first["batch_id"]})
            assert keys == 96
    finally:
        db.dispose()


def test_reject_changed_header(tmp_path: Path):
    book = Workbook()
    book.active.title = "Inventory"
    book.active.append(["unknown_column"])
    path = tmp_path / "wrong.xlsx"
    book.save(path)
    with pytest.raises(ValueError, match="header"):
        list(records(path.read_bytes()))
