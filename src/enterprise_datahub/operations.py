"""Read-only operational snapshot. Check age is not business data freshness."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from enterprise_datahub.database import engine

router = APIRouter(tags=["Operations"])
EXPECTED = ("crm_customers", "erp_sales", "warehouse_inventory")


class Source(BaseModel):
    source: str
    checks_performed: int
    failed_checks: int
    last_checked_at: datetime | None
    open_incidents: int
    active_holds: int
    held_records: int


class Snapshot(BaseModel):
    status: Literal["clear", "attention", "incomplete"]
    observed_at: datetime
    missing_sources: list[str]
    unchecked_sources: list[str]
    checks_performed: int
    failed_checks: int
    open_incidents: int
    active_holds: int
    held_records: int
    sources: list[Source]


def summarize(sources: list[Source]) -> Snapshot:
    missing = sorted(set(EXPECTED) - {s.source for s in sources})
    unchecked = [s.source for s in sources if not s.checks_performed or s.last_checked_at is None]
    incidents = sum(s.open_incidents for s in sources)
    holds = sum(s.active_holds for s in sources)
    return Snapshot(
        status="attention" if incidents or holds else "incomplete" if missing or unchecked else "clear",
        observed_at=datetime.now(timezone.utc), missing_sources=missing, unchecked_sources=unchecked,
        checks_performed=sum(s.checks_performed for s in sources),
        failed_checks=sum(s.failed_checks for s in sources),
        open_incidents=incidents, active_holds=holds,
        held_records=sum(s.held_records for s in sources), sources=sources,
    )


@router.get("/operations/summary", responses={503: {"description": "Warehouse unavailable"}})
def summary() -> Snapshot:
    """Current incidents and holds with cumulative quality counts across all sources."""
    try:
        with engine().connect() as conn:
            rows = conn.execute(text(
                "SELECT source, checks_performed, failed_checks, last_checked_at, "
                "open_incidents, active_holds, held_records "
                "FROM platform.quality_monitor ORDER BY source"
            )).mappings()
            return summarize([Source(**row) for row in rows])
    except SQLAlchemyError:
        raise HTTPException(503, detail={"code": "warehouse_unavailable"}) from None
