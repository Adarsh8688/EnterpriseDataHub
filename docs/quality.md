# Quality evidence and recovery

Phase 4.1 introduces the storage contract. No ingestion or dbt filters change.

| Object in platform | Business purpose and grain |
| --- | --- |
| quality_rules | One definition per source, code and version. Publish a new version when logic or severity changes. The initial payload_object rule describes the Bronze JSON contract. |
| quality_results | One measurement per run, rule version and file batch or CRM page. Retry the same key with ON CONFLICT DO NOTHING. Use a new run for revalidation. |
| quality_incidents | One case per failed result. A null resolved_at means open. |
| quality_quarantine | One affected Bronze record per incident. A null released_at means held. No copied payloads or customer attributes. |
| quality_scores | Historical pass percentage per result, calculated as 100 times passed checks divided by checked records. Empty inputs have no score. Multiple rules can fail on the same row, so counts across rules are not distinct bad records. |

A file replay may use an earlier batch. Follow ingestion_batches.run_id to the original load.
For CSV and Excel, record_key is the Bronze record_number within batch_id.
For CRM it is event_id within page_id. Follow crm_pages.run_id to the original poll.
The database checks source consistency and record existence. The validator must choose
the correct same-source input and reconcile distinct failed keys with failed_count
in one transaction. Quarantine is currently a register only. No rows are automatically blocked.

hub_ingest can append evidence and set release and resolution times. It cannot change
rule definitions or result counts. The status and dbt roles receive no new access.
Keep synthetic tests in a disposable Compose project. The SQL test rolls back its rows,
but identity sequences can advance. Downgrading 0007 drops quality history.
Never use downgrade for routine recovery.

## Acceptance

Run the Compose API and test suite on PostgreSQL 16. Confirm readiness reports 0007,
all tests pass, and the existing dbt build and freshness checks still pass on the
sample feeds. CI checks the revision. No new Python dependencies are required.

For German Data Engineer roles, demonstrate how a failed stock check can be traced
to a specific workbook row after replay. For Analytics Engineer roles, explain why
a missing observation differs from a perfect score and why rule versions matter.

## Phase 4.2 – Read-only validation

The Phase 4.1 local run passed 13 Python tests, 12 dbt models, 38 data tests
and three freshness checks. Phase 4.2 adds a separate validation layer.
Run `docker compose --profile test run --build --rm tests` to test it.

Use validate_input(connection, source, input_id) from enterprise_datahub.quality
with the ingestion role. Supply a batch ID for files or page ID for CRM.
Install the quality extra for standalone Python use. The test image includes it.

Version 1 assumes positive EUR invoice amounts with at most two decimal places,
positive integer quantities, ISO dates, nonblank identifiers and CRM attributes,
and integer stock counts with reservations no greater than on-hand units.
Returns, free items and other currencies require a policy decision before enforcement.

Each rule reports its own denominator and failed keys. Field checks skip non-object
payloads. Balance checks skip invalid counts. Empty inputs have no measured rows.
Extra fields are tolerated. The function loads one input into memory and returns
no payload values. Only payload_object is registered in 0007. Register remaining
codes before persisting results. No automatic quarantine or pipeline gating yet.

## Phase 4.3 – Reproducible failure cases

Phase 4.2 passed all 18 local Docker tests. Run the new cases with
docker compose --profile test run --build --rm tests pytest -q tests/test_bad_data.py

These synthetic inputs stay in the test image. Never load them into shared Bronze.
Sales and inventory exercise the existing parsers. The CRM JSON represents a page
after event 40 and tests the decoded payload without HTTP or cursor persistence.

| Input | Expected failed keys | Rule failures | Distinct bad records |
| --- | --- | ---: | ---: |
| CSV | 2 (quantity and price), 3 (date), 4 (currency) | 4 | 3 |
| CRM | 42 (customer ID), 43 (region and segment) | 3 | 2 |
| Excel | 2 (over-reserved), 3 (negative stock), 4 (negative reservation) | 3 | 3 |

Each source contains four rows including valid controls. Only valid integer counts
enter the stock balance check. For quarantine reporting, count each affected record
once within its source and batch or page, even when multiple rules flag it.

## Phase 4.4 – Automatic quarantine

Phase 4.3 passed all 22 Docker tests. Revision 0008 adds 19 error rules.
For each file batch or original CRM page, the loaders evaluate v1 rules before
committing Bronze. Each failed rule creates one incident with one hold per failed
key. Infrastructure or registry errors roll the load back and mark the run failed.
A successful ingestion can still have held records. Freshness measures the poll.

Evidence is keyed by original run, input and rule version. Replay fills missing
results and preserves prior holds and releases. Incremental CRM loads validate
only touched original pages. Replay files and use CRM --full for historical inputs.
Migration alone does not backfill old inputs. Unchecked historical rows remain visible.

The accepted_* views exclude records with any unreleased hold before dbt casts.
Rebuild dbt after migration and after any release. A prior valid version can
remain visible when a later version is held. This is a reporting filter, not
an access boundary. Existing dbt raw read grants are unchanged. Only release
a row if it is safe for downstream casts. Closing an incident alone does not
release its records. Review and release workflows are outside this milestone.

Run the Compose tests, replay the three demo feeds, then run scripts/verify-warehouse.ps1.
The tests use savepoints and discard bad inputs. They verify replay, multiple
holds, CRM and workbook filtering, and rollback after partial evidence writes.
A downgrade is blocked when results reference new rules to protect history.

## Phase 4.5 - Quality monitoring API

Phase 4.4 passed 26 local Python tests, 38 dbt tests and three freshness checks.
Revision 0009 exposes a single aggregate view to hub_status. The API does not
return raw payloads, record keys or customer identifiers. Keep the service
bound to localhost until authentication is implemented.

| GET path | Dashboard use |
| --- | --- |
| /quality/summary | Compare all-time checks, failures, weighted pass rate and last evaluation by source |
| /quality/incidents | Compare open cases with all cases, including resolved ones |
| /quality/quarantine | Distinguish active rule holds from affected records |

The pass rate divides passed checks by all evaluated checks. With zero checks
the percentage is null. The last evaluation timestamp is not a freshness poll.
Two holds on the same row count as two holds and one affected record.
File keys include the batch and CRM keys include the page. Resolving a case
does not release a hold. API database errors return HTTP 503 without SQL details.

Run docker compose up --build --wait api and check /ready for revision 0009.
Run docker compose --profile test run --build --rm tests and compare the
three endpoints with SELECT * FROM platform.quality_monitor ORDER BY source.
