"""Generate and ingest synthetic ERP invoice lines."""
import argparse
import csv
import io
import json
import random
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy.engine import Engine

from enterprise_datahub.database import engine
from enterprise_datahub.file_batches import load_file

FIELDS = ("invoice_id", "line_number", "invoice_date", "customer_id", "product_id",
          "quantity", "unit_price_eur", "currency")


def generate(path: Path, rows: int = 100, seed: int = 42) -> None:
    if rows < 1:
        raise ValueError("rows must be positive")
    rng = random.Random(seed)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(FIELDS)
        for i in range(rows):
            day = date(2026, 1, 1) + timedelta(days=(i // 3) % 90)
            cents = rng.randint(100, 50000)
            writer.writerow((f"INV-{i // 3 + 1:07}", i % 3 + 1, day,
                             f"C-{i // 3 % 80:03}", f"P-{rng.randrange(24):03}",
                             rng.randint(1, 15), f"{cents // 100}.{cents % 100:02}", "EUR"))


def records(data: bytes):
    reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if next(reader, []) != list(FIELDS):
        raise ValueError("Unexpected ERP sales header")
    for number, row in enumerate(reader, 1):
        if len(row) != len(FIELDS):
            raise ValueError(f"Unexpected field count at record {number}")
        yield {"number": number, "payload": json.dumps(dict(zip(FIELDS, row)))}


def ingest(db: Engine, path: Path) -> dict:
    return load_file(db, path, "erp_sales", records)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    generator = commands.add_parser("generate")
    generator.add_argument("file", type=Path)
    generator.add_argument("--rows", type=int, default=100)
    generator.add_argument("--seed", type=int, default=42)
    commands.add_parser("load").add_argument("file", type=Path)
    args = parser.parse_args()
    if args.action == "generate":
        generate(args.file, args.rows, args.seed)
    else:
        print(json.dumps(ingest(engine(), args.file)))


if __name__ == "__main__":
    main()
