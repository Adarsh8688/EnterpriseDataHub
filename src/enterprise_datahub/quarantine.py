"""Atomic quality evidence for an immutable Bronze input."""
from sqlalchemy import Connection, text

from enterprise_datahub.quality import validate_input


def quarantine(conn: Connection, source: str, input_id: int) -> None:
    """Participate in the caller's transaction. Replays use the original run."""
    results = validate_input(conn, source, input_id)
    crm = source == "crm_customers"
    parent = "bronze.crm_pages" if crm else "platform.ingestion_batches"
    run = conn.execute(text(f"SELECT run_id FROM {parent} WHERE id=:id"),
                       {"id": input_id}).scalar_one()
    rules = {(r.code, r.version): r.id for r in conn.execute(text("""
        SELECT q.id, q.code, q.version FROM platform.quality_rules q
        JOIN platform.data_sources s ON s.id=q.source_id WHERE s.name=:source
    """), {"source": source})}
    for result in results:
        rule = rules.get((result.code, result.version))
        if rule is None:
            raise RuntimeError(f"Unregistered quality rule: {source}.{result.code}")
        result_id = conn.scalar(text("""
            INSERT INTO platform.quality_results
                (rule_id, run_id, batch_id, page_id, checked_count, failed_count)
            VALUES (:rule,:run,:batch,:page,:checked,:failed)
            ON CONFLICT (run_id,rule_id,batch_id,page_id) DO NOTHING RETURNING id
        """), {"rule": rule, "run": run, "batch": None if crm else input_id,
               "page": input_id if crm else None, "checked": result.checked_count,
               "failed": len(result.failed_keys)})
        if result_id is None or not result.failed_keys:
            continue
        conn.execute(text("INSERT INTO platform.quality_incidents(result_id) VALUES (:id)"),
                     {"id": result_id})
        conn.execute(text("""
            INSERT INTO platform.quality_quarantine(result_id,record_key) VALUES (:id,:key)
        """), [{"id": result_id, "key": key} for key in result.failed_keys])
