"""Seeded sales simulation. Requires psql and a disposable database with TEMP access."""
import argparse
import json
import math
import platform
import random
import subprocess
from datetime import datetime, timezone
from decimal import Decimal
from statistics import median

PROFILES = {"small": 1200, "medium": 12000, "large": 120000}
SEED = 42
REPEATS = 30


def fixture(size):
    rng = random.Random(SEED)
    lines = []
    expected = {}
    for i in range(size):
        invoice = i // 3
        month, region = (invoice % 90) // 30 + 1, (invoice % 80) % 4
        qty, cents = rng.randint(1, 15), rng.randint(100, 50000)
        lines.append(f"{invoice},{month},{region},{qty},{cents // 100}.{cents % 100:02d}")
        group = expected.setdefault((month, region), [0, 0, 0])
        group[0] += int(i % 3 == 0)
        group[1] += qty
        group[2] += qty * cents
    return lines, expected


def profile(size, docker):
    lines, expected = fixture(size)
    query = """SELECT m,r,count(DISTINCT invoice),sum(qty),sum(qty*price)
               FROM pg_temp.edh_lines GROUP BY m,r ORDER BY m,r;"""
    sql = f"""BEGIN;
SET LOCAL statement_timeout = '30s';
SELECT current_setting('server_version');
CREATE TEMP TABLE edh_lines(invoice int,m int,r int,qty int,price numeric(16,2));
SELECT clock_timestamp() AS started \\gset
COPY pg_temp.edh_lines FROM STDIN WITH (FORMAT csv);
{chr(10).join(lines)}
\\.
SELECT extract(epoch from clock_timestamp() - :'started'::timestamptz);
ANALYZE pg_temp.edh_lines;
{query}
""" + ("\\echo SAMPLE\n\\timing on\n" + query + "\n\\timing off\n") * REPEATS + "ROLLBACK;\n"
    command = ["psql", "-X", "-w", "-qAt", "-v", "ON_ERROR_STOP=1"]
    if docker:
        command = ["docker", "compose", "exec", "-T", "db", *command, "-U", "postgres", "-d", "enterprisehub"]
    raw = subprocess.run(command, input=sql, text=True, stdout=subprocess.PIPE,
                         check=True, timeout=180).stdout
    head, *samples = raw.split("SAMPLE\n")
    version, elapsed, *warm = head.splitlines()
    durations = []
    errors = 0
    for sample in samples:
        *rows, timing = sample.splitlines()
        durations.append(float(timing.split()[1].replace(",", ".")))
        actual = {}
        for row in rows:
            m, r, invoices, units, amount = row.split("|")
            actual[int(m), int(r)] = [int(invoices), int(units), Decimal(amount) * 100]
        errors += int(actual != expected or len(rows) != len(expected))
    if len(durations) != REPEATS or len(warm) != len(expected):
        raise RuntimeError("Incomplete benchmark")
    return dict(postgres=version, rows=size, copy_rows_s=round(size / float(elapsed)),
                p50_ms=round(median(durations), 3),
                p95_ms=sorted(durations)[math.ceil(.95 * REPEATS) - 1], mismatched_runs=errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compose", action="store_true", help="Use the local demo db container")
    args = parser.parse_args()
    results = {name: profile(size, args.compose) for name, size in PROFILES.items()}
    print(json.dumps(dict(simulation=True, seed=SEED, python=platform.python_version(),
                          measured_at=datetime.now(timezone.utc).isoformat(),
                          queries_per_profile=REPEATS, results=results), indent=2))
    raise SystemExit(int(any(row["mismatched_runs"] for row in results.values())))
