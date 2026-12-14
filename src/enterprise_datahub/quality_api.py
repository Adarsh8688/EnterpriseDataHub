"""Aggregate monitoring only. No raw payloads or individual record identifiers."""
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from enterprise_datahub.database import engine

router = APIRouter(prefix="/quality", tags=["Data quality"],
                   responses={503: {"description": "Warehouse unavailable"}})


class Summary(BaseModel):
    source: str
    quality_results: int
    checks_performed: int
    failed_checks: int
    quality_percentage: float | None
    last_checked_at: datetime | None


class Incidents(BaseModel):
    source: str
    total_incidents: int
    open_incidents: int


class Quarantine(BaseModel):
    source: str
    active_holds: int
    held_records: int


def _read[T: BaseModel](model: type[T], columns: str) -> list[T]:
    try:
        with engine().connect() as conn:
            rows = conn.execute(text(
                f"SELECT {columns} FROM platform.quality_monitor ORDER BY source"
            )).mappings()
            return [model(**row) for row in rows]
    except SQLAlchemyError:
        raise HTTPException(503, detail={"code": "warehouse_unavailable"}) from None


@router.get("/summary")
def summary() -> list[Summary]:
    """All-time weighted check pass rate by source. Null means no checks."""
    return _read(Summary, "source, quality_results, checks_performed, failed_checks, "
                          "quality_percentage, last_checked_at")


@router.get("/incidents")
def incidents() -> list[Incidents]:
    """Historical and currently open incidents by source."""
    return _read(Incidents, "source, total_incidents, open_incidents")


@router.get("/quarantine")
def quarantine() -> list[Quarantine]:
    """Count active rule holds and distinct affected Bronze records."""
    return _read(Quarantine, "source, active_holds, held_records")
