import os
import unittest
from contextlib import contextmanager
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import parse_qs
from unittest.mock import patch
from wsgiref.simple_server import make_server

from sqlalchemy import create_engine, text

from enterprise_datahub import crm, crm_fixture
from enterprise_datahub.database import engine


class RollbackDatabase:
    """Exercise each loader transaction as a savepoint in a disposable outer transaction."""
    def __init__(self, connection):
        self.connection = connection

    @contextmanager
    def begin(self):
        with self.connection.begin_nested():
            yield self.connection


class CrmTests(unittest.TestCase):
    def setUp(self):
        url = engine().url.set(username="hub_ingest", password=os.environ["INGEST_PASSWORD"])
        db = create_engine(url)
        self.addCleanup(db.dispose)
        self.conn = db.connect()
        self.addCleanup(self.conn.close)
        self.conn.begin()
        self.db = RollbackDatabase(self.conn)
        self.start = self.conn.scalar(text("SELECT COALESCE(max(event_id),0) FROM bronze.crm_events"))
        self.fail_after = None
        self.failures = 0

        def app(environ, start_response):
            after = int(parse_qs(environ["QUERY_STRING"])["after"][0])
            if self.fail_after == after:
                self.failures += 1
                start_response("503 Service Unavailable", [])
                return [b"try again"]
            return crm_fixture.application(environ, start_response)

        self.server = make_server("127.0.0.1", 0, app)
        self.url = f"http://127.0.0.1:{self.server.server_port}/customers"
        thread = Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        env = patch.dict(os.environ, {"CRM_EVENT_COUNT": str(self.start + 7)})
        env.start()
        self.addCleanup(env.stop)

    def test_pagination_incremental_and_full_replay(self):
        first = crm.ingest(self.db, self.url, limit=3)
        self.assertEqual((first["inserted"], first["nonempty_pages"]), (7, 3))
        self.assertEqual(crm.ingest(self.db, self.url)["nonempty_pages"], 0)
        self.assertEqual(crm.ingest(self.db, self.url, full=True)["inserted"], 0)
        self.assertEqual(first["cursor"], self.start + 7)

    def test_failed_page_retries_then_recovers(self):
        self.fail_after = self.start + 3
        with self.assertRaises(HTTPError):
            crm.ingest(self.db, self.url, limit=3)
        self.assertEqual(self.failures, 3)
        self.assertEqual(self.conn.scalar(text("SELECT COALESCE(max(event_id),0) FROM bronze.crm_events")), self.start)
        self.fail_after = None
        self.assertEqual(crm.ingest(self.db, self.url, limit=3)["inserted"], 7)
