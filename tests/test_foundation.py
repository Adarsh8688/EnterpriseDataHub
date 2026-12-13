import json
from urllib.request import urlopen

import pytest
from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from enterprise_datahub import api
from enterprise_datahub.database import engine


@pytest.mark.parametrize(("path", "status"), [("health", "alive"), ("ready", "ready")])
def test_service_status(path: str, status: str) -> None:
    with urlopen(f"http://api:8000/{path}", timeout=8) as response:
        assert json.load(response)["status"] == status


def test_openapi_contract() -> None:
    with urlopen("http://api:8000/openapi.json", timeout=5) as response:
        assert {"/health", "/ready"} <= json.load(response)["paths"].keys()


def test_runtime_permissions_and_schemas() -> None:
    with engine().connect() as conn:
        assert conn.scalar(text("SELECT current_user")) == "hub_status"
        for schema in ("bronze", "silver", "gold", "platform"):
            assert conn.scalar(text("SELECT to_regnamespace(:name) IS NOT NULL"), {"name": schema})
            assert not conn.scalar(text("SELECT has_schema_privilege(:name, 'CREATE')"), {"name": schema})
        assert not conn.scalar(text("SELECT has_table_privilege('public.alembic_version','UPDATE')"))


def test_outage_is_sanitised(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable():
        raise OperationalError("private connection details", None, Exception())

    monkeypatch.setattr(api, "engine", unavailable)
    with pytest.raises(HTTPException) as failure:
        api.ready()
    assert failure.value.status_code == 503
    assert failure.value.detail == {"code": "warehouse_unavailable"}
