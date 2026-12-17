from datetime import date
from unittest.mock import patch

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError

from enterprise_datahub import analytics
from enterprise_datahub.api import app


def test_period() -> None:
    day = date(2026, 1, 2)
    assert analytics.period(day, day) == {"start": day, "end": day}
    with pytest.raises(HTTPException) as exc:
        analytics.period(day, date(2026, 1, 1))
    assert exc.value.status_code == 422


def test_failure_hides_database_details() -> None:
    with patch.object(analytics, "engine", side_effect=OperationalError("private", None, Exception())):
        with pytest.raises(HTTPException) as exc:
            next(analytics.session())
    assert exc.value.status_code == 503
    assert exc.value.detail == {"code": "analytics_unavailable"}


def test_read_only_routes() -> None:
    paths = app.openapi()["paths"]
    routes = [path for path in paths if path.startswith("/analytics/")]
    assert len(routes) == 7
    assert all(set(paths[path]) == {"get"} for path in routes)
