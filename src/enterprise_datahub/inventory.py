"""Generate and load simulated warehouse snapshots."""
import argparse
import json
import random
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile, ZipInfo

from openpyxl import Workbook, load_workbook
from sqlalchemy.engine import Engine

from enterprise_datahub.database import engine
from enterprise_datahub.file_batches import load_file

FIELDS = ("snapshot_date", "warehouse_id", "product_id", "on_hand", "reserved")


def generate(path: Path, days: int = 2, seed: int = 42) -> None:
    if days < 1:
        raise ValueError("days must be positive")
    rng = random.Random(seed)
    book = Workbook()
    sheet = book.active
    sheet.title = "Inventory"
    sheet.append(FIELDS)
    for offset in range(days):
        day = date(2026, 1, 1) + timedelta(days=offset)
        for warehouse in ("WH-HAM", "WH-BER"):
            for product in range(24):
                stock = rng.randint(0, 250)
                sheet.append((day, warehouse, f"P-{product:03}", stock, rng.randint(0, stock)))

    # Remove volatile Office timestamps and fix ZIP entry times for byte-stable replay.
    buffer = BytesIO()
    book.save(buffer)
    with ZipFile(buffer) as source, ZipFile(path, "w") as target:
        for name in source.namelist():
            content = source.read(name)
            if name == "docProps/core.xml":
                root = ElementTree.fromstring(content)
                for tag in ("created", "modified"):
                    node = root.find("{http://purl.org/dc/terms/}" + tag)
                    if node is not None:
                        root.remove(node)
                content = ElementTree.tostring(root)
            target.writestr(ZipInfo(name), content)


def records(data: bytes) -> Iterator[dict]:
    book = load_workbook(BytesIO(data), read_only=True, keep_links=False)
    try:
        if "Inventory" not in book.sheetnames:
            raise ValueError("Missing Inventory worksheet")
        sheet = book["Inventory"]
        sheet.reset_dimensions()
        rows = sheet.iter_rows(values_only=True)
        if next(rows, ()) != FIELDS:
            raise ValueError("Unexpected Inventory header")
        count = 0
        for count, values in enumerate(rows, 1):
            if len(values) != len(FIELDS):
                raise ValueError(f"Incorrect width at worksheet row {count + 1}")
            row = dict(zip(FIELDS, values))
            day = row["snapshot_date"]
            if isinstance(day, datetime) and day.time() == datetime.min.time():
                row["snapshot_date"] = day.date().isoformat()
            yield {"number": count, "payload": json.dumps(row, default=str)}
        if not count:
            raise ValueError("Empty Inventory worksheet")
    finally:
        book.close()


def ingest(db: Engine, path: Path) -> dict:
    return load_file(db, path, "warehouse_inventory", records)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as folder:
        path = args.file
        if path is None:
            path = Path(folder) / "inventory.xlsx"
            generate(path)
        print(json.dumps(ingest(engine(), path)))


if __name__ == "__main__":
    main()
