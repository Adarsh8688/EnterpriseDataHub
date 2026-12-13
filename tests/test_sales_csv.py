import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

from enterprise_datahub.database import engine
from enterprise_datahub.sales_csv import generate, ingest


class SalesBatchTests(unittest.TestCase):
    def setUp(self):
        url = engine().url.set(username="hub_ingest", password=os.environ["INGEST_PASSWORD"])
        self.db = create_engine(url)
        self.addCleanup(self.db.dispose)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "sales.csv"
        self.seed = uuid4().int
        generate(self.path, 12, self.seed)

    def test_concurrent_replay_preserves_original(self):
        original = self.path.read_bytes()
        generate(self.path, 12, self.seed)
        self.assertEqual(self.path.read_bytes(), original)
        with ThreadPoolExecutor(max_workers=2) as workers:
            loads = list(workers.map(lambda _: ingest(self.db, self.path), range(2)))
        self.assertEqual(sorted(r["replayed"] for r in loads), [False, True])
        self.assertEqual(len({r["batch_id"] for r in loads}), 1)
        self.assertEqual({r["rows"] for r in loads}, {12})
        with self.db.connect() as conn:
            data = conn.scalar(text("SELECT original_bytes FROM platform.ingestion_batches WHERE id=:id"),
                               {"id": loads[0]["batch_id"]})
            self.assertEqual(bytes(data), original)

    def test_partial_file_rolls_back(self):
        generate(self.path, 510, self.seed)
        with self.path.open("ab") as stream:
            stream.write(b"missing,columns\n")
        with self.assertRaisesRegex(ValueError, "field count"):
            ingest(self.db, self.path)
        with self.db.connect() as conn:
            count = conn.scalar(text("SELECT count(*) FROM platform.ingestion_batches WHERE original_bytes=:data"),
                                {"data": self.path.read_bytes()})
            self.assertEqual(count, 0)
