"""Load the simulated CRM's immutable change feed into Bronze."""
import argparse
import hashlib
import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from sqlalchemy import text
from sqlalchemy.engine import Engine

from enterprise_datahub.database import engine
from enterprise_datahub.quarantine import quarantine


def fetch(url: str, after: int, limit: int) -> bytes:
    address = url + "?" + urlencode({"after": after, "limit": limit})
    for attempt in range(3):
        try:
            with urlopen(address, timeout=5) as response:
                return response.read()
        except (URLError, TimeoutError) as error:
            if isinstance(error, HTTPError) and error.code not in {429, 500, 502, 503, 504}:
                raise
            if attempt == 2:
                raise
            time.sleep(0.2 * (2 ** attempt))
    raise AssertionError("unreachable")


def ingest(db: Engine, url: str, *, full: bool = False, limit: int = 25) -> dict:
    if not 1 <= limit <= 500:
        raise ValueError("page size must be between 1 and 500")
    with db.begin() as conn:
        source = conn.execute(text("SELECT id FROM platform.data_sources WHERE name='crm_customers' AND kind='rest'")).scalar_one()
        run = conn.scalar(text("INSERT INTO platform.pipeline_runs(source_id,status) VALUES (:source,'running') RETURNING id"), {"source": source})
    inserted = pages = 0
    try:
        with db.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(:source)"), {"source": source})
            cursor = 0 if full else conn.scalar(text("SELECT COALESCE(max(event_id),0) FROM bronze.crm_events"))
            inputs: set[int] = set()
            while True:
                data = fetch(url, cursor, limit)
                body = json.loads(data)
                events, more = body["events"], body["has_more"]
                if not isinstance(events, list) or type(more) is not bool or len(events) > limit or (more and not events):
                    raise ValueError("Invalid CRM page envelope")
                if events:
                    digest = hashlib.sha256(data).hexdigest()
                    page_id = conn.scalar(text("""
                        INSERT INTO bronze.crm_pages(run_id,after_event,sha256,response_bytes)
                        VALUES (:run,:cursor,:digest,:data) ON CONFLICT (sha256) DO NOTHING RETURNING id
                    """), {"run": run, "cursor": cursor, "digest": digest, "data": data})
                    if page_id is None:
                        page_id = conn.scalar(text("SELECT id FROM bronze.crm_pages WHERE sha256=:digest"), {"digest": digest})
                    pages += 1
                for event in events:
                    if type(event.get("event_id")) is not int or event["event_id"] != cursor + 1 or not isinstance(event.get("customer_id"), str):
                        raise ValueError("Unexpected CRM event schema or sequence")
                    cursor += 1
                    values = {"id": cursor, "page": page_id, "payload": json.dumps(event)}
                    saved = conn.scalar(text("""
                        INSERT INTO bronze.crm_events(event_id,page_id,payload) VALUES (:id,:page,CAST(:payload AS jsonb))
                        ON CONFLICT (event_id) DO NOTHING RETURNING event_id
                    """), values)
                    if saved is not None:
                        inserted += 1
                        inputs.add(page_id)
                    elif not conn.scalar(text("SELECT payload=CAST(:payload AS jsonb) FROM bronze.crm_events WHERE event_id=:id"), values):
                        raise ValueError("Previously observed CRM event changed")
                    else:
                        # Re-pagination can refer to an event stored on a different page.
                        inputs.add(conn.execute(text("""
                            SELECT page_id FROM bronze.crm_events WHERE event_id=:id
                        """), values).scalar_one())
                if not more:
                    break
            for original_page in sorted(inputs):
                quarantine(conn, "crm_customers", original_page)
            conn.execute(text("UPDATE platform.pipeline_runs SET status='succeeded', finished_at=clock_timestamp() WHERE id=:run"), {"run": run})
    except Exception:
        with db.begin() as conn:
            conn.execute(text("UPDATE platform.pipeline_runs SET status='failed', finished_at=clock_timestamp() WHERE id=:run"), {"run": run})
        raise
    return {"run_id": run, "nonempty_pages": pages, "inserted": inserted, "cursor": cursor}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    print(json.dumps(ingest(engine(), os.environ["CRM_URL"], full=args.full)))
