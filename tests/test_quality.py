import os
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine

from enterprise_datahub import api
from enterprise_datahub.database import engine


def test_previous_revision_is_pending(monkeypatch: pytest.MonkeyPatch) -> None:
    db = MagicMock()
    db.connect.return_value.__enter__.return_value.scalar.return_value = "0006"
    monkeypatch.setattr(api, "engine", lambda: db)
    with pytest.raises(HTTPException) as error:
        api.ready()
    assert error.value.status_code == 503
    assert error.value.detail == {"code": "migration_pending"}


def test_quality_contract() -> None:
    url = engine().url.set(username="hub_ingest", password=os.environ["INGEST_PASSWORD"])
    db = create_engine(url)
    try:
        with db.connect() as conn:  # Close rolls back all fixture rows.
            conn.exec_driver_sql(Path(__file__).with_name("quality_contract.sql").read_text())
    finally:
        db.dispose()
