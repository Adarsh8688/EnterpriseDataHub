"""Internal question endpoint. Accept no SQL, role, or report parameters."""
import json
from datetime import datetime, timezone
from decimal import Decimal
from time import perf_counter
from uuid import uuid4
from typing import Any, Literal
from unicodedata import normalize

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from enterprise_datahub.catalogue import CATALOGUE
from enterprise_datahub.database import engine
from enterprise_datahub.planner import plan_report
from enterprise_datahub.sql_policy import MAX_ROWS, QueryRejected, Report, validate_report

app = FastAPI(title="EnterpriseDataHub Analyst", docs_url=None, redoc_url=None, openapi_url=None)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=512)
    language: Literal["auto", "en", "de"] = "auto"


class Answer(BaseModel):
    status: Literal["answered", "unsupported", "empty"]
    message: str
    report: str | None = None
    rows: list[dict[str, Any]] = Field(default_factory=list)


def _read(report: Report) -> list[dict[str, Any]]:
    approved = validate_report(report.sql)
    if approved != report:
        raise QueryRejected("Unexpected plan")
    with engine().begin() as conn:
        conn.execute(text("SET TRANSACTION READ ONLY"))
        conn.execute(text("SET LOCAL ROLE hub_ai_reader"))
        conn.execute(text("SET LOCAL search_path = pg_catalog"))
        conn.execute(text("SET LOCAL statement_timeout = '3s'"))
        identity = conn.execute(text(
            "SELECT session_user, current_user, current_setting('transaction_read_only')"
        )).one()
        if tuple(identity) != ("hub_ai_runtime", "hub_ai_reader", "on"):
            raise QueryRejected("Invalid execution context")
        return [dict(row) for row in conn.execute(text(approved.sql)).mappings()]


def _german(request: Question) -> bool:
    if request.language != "auto":
        return request.language == "de"
    words = normalize("NFC", request.question).casefold().replace("?", "").replace(".", "").split()
    return bool(set(words) & {
        "umsatz", "gesamtumsatz", "lager", "bestand", "bestands", "lagerbestand",
        "wie", "welche", "bitte", "zeige", "verlauf",
    })


def _number(value: Decimal | int, de: bool, euro: bool = False) -> str:
    digits = f"{value:,.2f}" if euro else f"{value:,}"
    if de:
        return digits.translate(str.maketrans(",.", ".,")) + (" €" if euro else "")
    return ("€" if euro else "") + digits


def _answer(name: str, rows: list[dict[str, Any]], de: bool) -> Answer:
    if not rows or (name == "total_revenue" and rows[0]["revenue_eur"] is None):
        return Answer(status="empty", message="Keine Daten." if de else "No data.", report=name)
    first = rows[0]
    if name == "total_revenue":
        amount = _number(first["revenue_eur"], de, True)
        msg = f"Der Gesamtumsatz beträgt {amount}." if de else f"Total revenue is {amount}."
    elif name == "regional_revenue":
        top = first["revenue_eur"]
        leaders = ", ".join(r["region"] for r in rows if r["revenue_eur"] == top)
        amount = _number(top, de, True)
        msg = (f"Höchster Umsatz pro Region: {leaders} ({amount})." if de else
               f"Highest regional revenue: {leaders} ({amount}).")
    elif name == "stock_trend":
        value = _number(first["available_units"], de)
        day = first["snapshot_date"]
        msg = (f"Verfügbarer Bestand am {day}: {value} Einheiten." if de else
               f"Available stock on {day}: {value} units.")
    elif name == "warehouse_stock":
        msg = ("Bestand je Lager und Stichtag, neueste zuerst." if de else
               "Stock by warehouse and snapshot date, newest first.")
    else:
        msg = ("Umsatz, Rechnungen und Absatz je Monat und Region." if de else
               "Revenue, invoices and units sold by month and region.")
    if len(rows) == MAX_ROWS:
        msg += " Maximal 100 Zeilen angezeigt." if de else " Showing up to 100 rows."
    return Answer(status="answered", message=msg, report=name, rows=rows)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "alive"}


def _audit(outcome: str, report: str | None, count: int, elapsed: float) -> None:
    event = {
        "event": "analyst_request",
        "event_id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "outcome": outcome,
        "report": report if any(item.name == report for item in CATALOGUE) else None,
        "row_count": count,
        "duration_ms": round(elapsed * 1000, 2),
    }
    try:
        print(json.dumps(event), flush=True)
    except OSError:
        # A broken stdout stream must not mask a database failure.
        pass


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Any, exc: RequestValidationError) -> JSONResponse:
    _audit("invalid_input", None, 0, 0)
    return JSONResponse(status_code=422, content={"detail": "invalid_input"})


@app.post("/ask")
def ask(request: Question) -> Answer:
    started = perf_counter()
    outcome, name, count = "error", None, 0
    try:
        de = _german(request)
        plan = plan_report(request.question)
        if plan.status != "approved" or plan.report is None:
            outcome = plan.status if plan.status != "approved" else "error"
            return Answer(status="unsupported", message=(
                "Diese Frage wird nicht unterstützt. Bitte ein Beispiel wählen." if de else
                "Unsupported question. Try one of the examples."
            ))
        name = plan.report.name
        try:
            rows = _read(plan.report)
        except (SQLAlchemyError, QueryRejected) as exc:
            outcome = "policy_rejected" if isinstance(exc, QueryRejected) else "database_error"
            raise HTTPException(503, detail="report_unavailable") from None
        answer = _answer(name, rows, de)
        outcome, count = answer.status, len(answer.rows)
        return answer
    finally:
        _audit(outcome, name, count, perf_counter() - started)
