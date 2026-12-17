"""Aggregate reporting endpoints. Only fixed server-side SQL fragments are used."""
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import Connection, text
from sqlalchemy.exc import SQLAlchemyError

from enterprise_datahub.database import engine

router = APIRouter(prefix="/analytics", tags=["Analytics"],
                   responses={503: {"description": "Gold data unavailable"}})


class Sales(BaseModel):
    revenue_eur: Decimal
    invoices: int
    units_sold: int
    active_customers: int
    average_invoice_eur: Decimal | None
    average_unit_price_eur: Decimal | None


class Day(Sales):
    invoice_date: date


class Region(Sales):
    region: str


class Product(Sales):
    product_id: str


class Stock(BaseModel):
    snapshot_date: date
    on_hand: int
    reserved: int
    available_units: int
    warehouses: int
    availability_pct: Decimal | None
    reservation_pct: Decimal | None


class Warehouse(Stock):
    warehouse_id: str
    warehouse_name: str


class Summary(BaseModel):
    sales: Sales
    inventory: Stock | None


def session() -> Iterator[Connection]:
    try:
        with engine().begin() as conn:
            conn.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            yield conn
    except SQLAlchemyError:
        raise HTTPException(503, detail={"code": "analytics_unavailable"}) from None


def period(start: date | None = None, end: date | None = None) -> dict[str, date | None]:
    if start and end and start > end:
        raise HTTPException(422, detail={"code": "invalid_date_range"})
    return {"start": start, "end": end}


DB = Annotated[Connection, Depends(session)]
Period = Annotated[dict[str, date | None], Depends(period)]
Row = dict[str, Any]


def _query(conn: Connection, sql: str, bounds: dict[str, date | None]) -> list[Row]:
    return [dict(row) for row in conn.execute(text(sql), bounds).mappings()]


SALES = """
    coalesce(sum(revenue_eur), 0) as revenue_eur,
    count(distinct invoice_id) as invoices,
    coalesce(sum(quantity), 0) as units_sold,
    count(distinct s.customer_id) as active_customers,
    round(sum(revenue_eur)::numeric / nullif(count(distinct invoice_id), 0), 2)
        as average_invoice_eur,
    round(sum(revenue_eur)::numeric / nullif(sum(quantity), 0), 2) as average_unit_price_eur
    from gold.fact_sales s
"""
DATES = """
    where invoice_date between coalesce(cast(:start as date), invoice_date)
                           and coalesce(cast(:end as date), invoice_date)
"""
STOCK = """
    with scoped as (
        select snapshot_date, warehouse_id, on_hand, reserved, available_units
        from gold.fact_inventory
        where snapshot_date between coalesce(cast(:start as date), snapshot_date)
                                and coalesce(cast(:end as date), snapshot_date)
    )
    select snapshot_date, sum(on_hand) as on_hand, sum(reserved) as reserved,
           sum(available_units) as available_units, count(distinct warehouse_id) as warehouses,
           round(100.0 * sum(available_units) / nullif(sum(on_hand), 0), 2) as availability_pct,
           round(100.0 * sum(reserved) / nullif(sum(on_hand), 0), 2) as reservation_pct
"""
LATEST = STOCK + " from scoped group by snapshot_date order by snapshot_date desc limit 1"


@router.get("/summary", response_model=Summary)
def summary(conn: DB, bounds: Period) -> Row:
    sales = _query(conn, "select " + SALES + DATES, bounds)[0]
    stock = _query(conn, LATEST, bounds)
    return {"sales": sales, "inventory": stock[0] if stock else None}


@router.get("/sales", response_model=list[Day])
def sales(conn: DB, bounds: Period) -> list[Row]:
    return _query(conn, "select invoice_date, " + SALES + DATES +
                  " group by invoice_date order by invoice_date", bounds)


@router.get("/sales/regions", response_model=list[Region])
def regions(conn: DB, bounds: Period) -> list[Row]:
    return _query(conn, "select region, " + SALES +
                  " join gold.dim_customer c using (customer_id) " + DATES +
                  " group by region order by revenue_eur desc, region", bounds)


@router.get("/sales/products", response_model=list[Product])
def products(conn: DB, bounds: Period) -> list[Row]:
    return _query(conn, "select product_id, " + SALES + DATES +
                  " group by product_id order by revenue_eur desc, product_id", bounds)


@router.get("/inventory", response_model=Stock | None)
def inventory(conn: DB, bounds: Period) -> Row | None:
    rows = _query(conn, LATEST, bounds)
    return rows[0] if rows else None


@router.get("/inventory/warehouses", response_model=list[Warehouse])
def warehouses(conn: DB, bounds: Period) -> list[Row]:
    return _query(conn, STOCK + """
        , warehouse_id, warehouse_name from scoped
        join gold.dim_warehouse using (warehouse_id)
        where snapshot_date = (select max(snapshot_date) from scoped)
        group by snapshot_date, warehouse_id, warehouse_name order by warehouse_id
    """, bounds)


@router.get("/inventory/trends", response_model=list[Stock])
def trends(conn: DB, bounds: Period) -> list[Row]:
    return _query(conn, STOCK + " from scoped group by snapshot_date order by snapshot_date", bounds)
