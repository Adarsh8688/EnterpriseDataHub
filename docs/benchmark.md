# Sales aggregation benchmark

## Docker Compose on PostgreSQL 16.15

On 19 December 2026 at 09:49:58 UTC, the local Docker simulation aggregated
120,000 invoice lines in 84.065 ms at the median and 113.944 ms at p95.
All 90 measured queries matched independently computed invoice counts,
unit totals and revenue across the three profiles.

| Profile | Invoice lines | COPY rows/s | Median ms | p95 ms | Mismatched runs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 1,200 | 259,011 | 1.248 | 1.902 | 0/30 |
| Medium | 12,000 | 844,951 | 7.500 | 9.833 | 0/30 |
| Large | 120,000 | 1,556,037 | 84.065 | 113.944 | 0/30 |

The client used Python 3.12.10 and seed 42. The database reported PostgreSQL
16.15 (Debian 16.15-1.pgdg13+2). Docker CPU and memory limits were not
recorded. The two environments differ, so timings cannot isolate the effect
of changing PostgreSQL versions.

## Isolated Windows instance on PostgreSQL 18.6

Simulation measured 19 December 2026 at 09:49 UTC. The largest profile
aggregated 120,000 invoice lines in 91.441 ms at the median. All 90
measured results matched the independent Python totals.

| Profile | Invoice lines | COPY rows/s | Median ms | p95 ms | Mismatched runs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 1,200 | 240,770 | 0.736 | 1.104 | 0/30 |
| Medium | 12,000 | 748,783 | 8.029 | 12.610 | 0/30 |
| Large | 120,000 | 1,024,870 | 91.441 | 113.915 | 0/30 |

## Reproduce

From the repository root with the local demo database running, use

    python scripts/benchmark_sales.py --compose

This uses the local database administrator through Docker Compose. It
creates only a temporary table inside a transaction per profile and rolls
back each transaction. Allow CPU and temporary disk capacity during the run.
For a separate database, configure standard libpq connection variables and
run python scripts/benchmark_sales.py with psql on PATH. Use a role with
TEMP permission. A nonzero exit indicates an error or reconciliation mismatch.

## Measurement boundary

The baseline used an isolated Windows PostgreSQL and psql 18.6 instance,
Python 3.12.10, AMD Ryzen 5 7430U, 12 logical processors and about 15.4 GiB
available to the runtime. The Docker demo uses PostgreSQL 16. Compare results
only after recording database settings, host and competing workloads.

Seed 42 resets for each profile. Each invoice has three lines. The simulation
uses three 30-day periods and four regions. One timed CSV COPY per profile
includes client transfer, excludes generation and measures temporary-table
loading. It does not measure durable ingestion, validation or dbt throughput.

After ANALYZE and one warm-up, one client runs 30 sequential aggregations
on the same snapshot. psql timing includes local round trips. The median
averages the middle two samples and p95 uses nearest rank. Each run compares
all monthly regional groups with Python counts, units and integer-cent
revenue. This is a simplified aggregation over generated lines, without
dimension joins, API calls or concurrent users. Results are a baseline,
not a production service target.
