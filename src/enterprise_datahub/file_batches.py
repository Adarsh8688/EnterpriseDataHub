"""Atomic raw-file ingestion. SQL identifiers come from the fixed registry below."""
import hashlib
from collections.abc import Callable, Iterator
from itertools import islice
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from enterprise_datahub.quarantine import quarantine

TARGETS = {
    "erp_sales": ("csv", "bronze.sales_records"),
    "warehouse_inventory": ("xlsx", "bronze.inventory_records"),
}


def load_file(db: Engine, path: Path, source_name: str, parse: Callable[[bytes], Iterator[dict]]) -> dict:
    kind, table = TARGETS[source_name]
    with db.begin() as conn:
        source = conn.execute(
            text("SELECT id FROM platform.data_sources WHERE name=:name AND kind=:kind"),
            {"name": source_name, "kind": kind},
        ).scalar_one()
        run = conn.execute(text("""
            INSERT INTO platform.pipeline_runs(source_id, status)
            VALUES (:source, 'running') RETURNING id
        """), {"source": source}).scalar_one()
    try:
        data = path.read_bytes()
        key = {"source": source, "digest": hashlib.sha256(data).hexdigest()}
        with db.begin() as conn:
            batch = conn.scalar(text("""
                INSERT INTO platform.ingestion_batches(source_id, run_id, sha256, filename, original_bytes)
                VALUES (:source, :run, :digest, :filename, :data)
                ON CONFLICT (source_id, sha256) DO NOTHING RETURNING id
            """), {**key, "run": run, "filename": path.name, "data": data})
            replay = batch is None
            if replay:
                batch = conn.execute(text("""
                    SELECT id FROM platform.ingestion_batches WHERE source_id=:source AND sha256=:digest
                """), key).scalar_one()
            else:
                rows = parse(data)
                while chunk := list(islice(rows, 500)):
                    conn.execute(text(f"""
                        INSERT INTO {table}(batch_id, record_number, payload)
                        VALUES (:batch, :number, CAST(:payload AS jsonb))
                    """), [dict(row, batch=batch) for row in chunk])
            quarantine(conn, source_name, batch)
            count = conn.scalar(text(f"SELECT count(*) FROM {table} WHERE batch_id=:batch"), {"batch": batch})
            conn.execute(text("UPDATE platform.pipeline_runs SET status='succeeded', finished_at=clock_timestamp() WHERE id=:run"), {"run": run})
        return {"run_id": run, "batch_id": batch, "rows": count, "replayed": replay}
    except Exception:
        with db.begin() as conn:
            conn.execute(text("UPDATE platform.pipeline_runs SET status='failed', finished_at=clock_timestamp() WHERE id=:run"), {"run": run})
        raise
