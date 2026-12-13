"""Read-only Pandera checks for one Bronze batch or CRM page."""
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import pandas as pd
import pandera.pandas as pa
from sqlalchemy import Connection, text


@dataclass(frozen=True, slots=True)
class Result:
    code: str
    checked_count: int
    failed_keys: tuple[int, ...]
    version: int = 1


def nonblank(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def day(value: object) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def positive_int(value: object) -> bool:
    return (isinstance(value, str) and bool(re.fullmatch(r"[0-9]{1,10}", value))
            and 0 < int(value) <= 2147483647)


def price(value: object) -> bool:
    return (isinstance(value, str)
            and bool(re.fullmatch(r"[0-9]{1,14}(?:[.][0-9]{1,2})?", value))
            and Decimal(value) > 0)


def stock(value: object) -> bool:
    return type(value) is int and 0 <= value <= 2147483647


FIELDS: dict[str, dict[str, Callable[[object], bool]]] = {
    "erp_sales": {
        "invoice_id": nonblank, "line_number": positive_int, "invoice_date": day,
        "customer_id": nonblank, "product_id": nonblank, "quantity": positive_int,
        "unit_price_eur": price,
        "currency": lambda v: isinstance(v, str) and v.strip().upper() == "EUR",
    },
    "crm_customers": {
        "customer_id": nonblank, "region": nonblank, "segment": nonblank,
        "event_id": lambda v: type(v) is int and 0 < v <= 9223372036854775807,
    },
    "warehouse_inventory": {
        "snapshot_date": day, "warehouse_id": nonblank, "product_id": nonblank,
        "on_hand": stock, "reserved": stock,
    },
}


def validate(source: str, records: Mapping[int, object]) -> tuple[Result, ...]:
    """Keys are file record numbers or CRM event IDs within a single input."""
    if source not in FIELDS or any(type(k) is not int or k <= 0 for k in records):
        raise ValueError("Invalid source or record key")
    results: list[Result] = []

    def evaluate(code: str, values: dict[int, object], predicate: Callable[[object], bool]) -> None:
        failed: tuple[int, ...] = ()
        if values:
            # Schema validation registers the pandas backend before standalone checks.
            # Keep nulls so each rule can attribute them to the original Bronze key.
            series = pa.SeriesSchema(dtype=object, nullable=True).validate(
                pd.Series(list(values.values()), index=list(values), dtype=object, name=code)
            )
            check = pa.Check(predicate, element_wise=True, ignore_na=False, name=code)
            mask = check(series).check_output
            if not isinstance(mask, pd.Series) or not mask.index.equals(series.index) or mask.isna().any():
                raise RuntimeError("Unexpected validation output")
            failed = tuple(sorted(int(k) for k in series.index[~mask]))
        results.append(Result(code, len(values), failed))

    evaluate("payload_object", dict(records), lambda item: isinstance(item, dict))
    rows = {k: v for k, v in records.items() if isinstance(v, dict)}
    for field, predicate in FIELDS[source].items():
        evaluate(f"valid_{field}", {k: row.get(field) for k, row in rows.items()}, predicate)
    if source == "warehouse_inventory":
        pairs = {k: (v["reserved"], v["on_hand"]) for k, v in rows.items()
                 if stock(v.get("reserved")) and stock(v.get("on_hand"))}
        evaluate("stock_balance", pairs, lambda pair: pair[0] <= pair[1])
    if source == "crm_customers":
        events = {k: v["event_id"] == k for k, v in rows.items() if type(v.get("event_id")) is int}
        evaluate("event_identity", events, bool)
    return tuple(results)


INPUTS = {
    "erp_sales": ("sales_records", "record_number", "batch_id"),
    "warehouse_inventory": ("inventory_records", "record_number", "batch_id"),
    "crm_customers": ("crm_events", "event_id", "page_id"),
}


def validate_input(conn: Connection, source: str, input_id: int) -> tuple[Result, ...]:
    """Load one identified input without writing evidence or altering Bronze."""
    if source not in INPUTS or type(input_id) is not int or input_id <= 0:
        raise ValueError("Invalid input")
    parent = ("bronze.crm_pages p JOIN platform.pipeline_runs r ON r.id=p.run_id"
              if source == "crm_customers" else "platform.ingestion_batches p")
    owner = "r" if source == "crm_customers" else "p"
    if not conn.scalar(text(f"""
        SELECT 1 FROM {parent} JOIN platform.data_sources s ON s.id={owner}.source_id
        WHERE p.id=:id AND s.name=:source
    """), {"id": input_id, "source": source}):
        raise ValueError("Input does not belong to source")
    table, key, parent_key = INPUTS[source]
    rows = conn.execute(text(f"""
        SELECT {key}, payload FROM bronze.{table} WHERE {parent_key}=:id
    """), {"id": input_id})
    return validate(source, {k: payload for k, payload in rows})
