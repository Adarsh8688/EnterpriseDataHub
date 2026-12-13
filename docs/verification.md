# Foundation verification — 13 December 2026

| Check | Evidence | Result |
|---|---|---|
| Python source syntax | Python 3.12.10 compileall over src, tests, scripts and migrations | Passed |
| Credentials helper | Ran twice and compared the local configuration hash after the second run | Passed; existing credentials preserved |
| Compose model | Docker Compose 5.5.1 validated the test profile with config -q | Passed |
| Native database smoke test | Started a temporary password-protected PostgreSQL 18 instance on loopback. Applied the bootstrap SQL, created a stand-in revision table, executed the SQL emitted by the upgrade and downgrade functions, then stopped the instance. | Passed for SQL only |
| Python environment | Created a 3.12 virtual environment. pip failed to resolve the package index hostname while installing build dependencies. | Dependencies and pytest execution unverified |
| Local Compose deployment | Developer PowerShell transcript shows healthy database and API containers. The published readiness endpoint returned ready at revision 0001. | Passed |
| Container integration tests | After moving the pytest cache to /tmp/pytest-cache, the developer rebuilt the test image and reran the suite against the healthy API. | 5 passed in 0.50 seconds. No warnings reported. |
| Migration replay and restart | The Foundation workflow checks both before reporting success. | Passed at commit 2a95939. |
| Publication | Developer pushed main and retrieved the GitHub check for 2a95939. The integration job reported completed and success. | Phase 1 accepted. |

## Phase 2 — sales CSV

On a disposable native PostgreSQL 18 instance, Alembic upgraded from 0001 to 0002. Two database integration tests passed. Concurrent loads of the same CSV returned one batch and preserved its bytes. A malformed record after the first 500 rows rolled back the entire batch. Migration replay, downgrade to 0001 and re-upgrade succeeded. Python 3.12 source compilation and Compose profile validation passed. The developer then ran the PostgreSQL 16 Compose suite. All 7 tests passed in 0.62 seconds with no reported warnings. The supplied output covers the suite; the two manual sales CLI receipts were not included.

## Phase 2 — CRM REST

Four sales and CRM integration tests passed on a disposable PostgreSQL 18 instance with a live local HTTP fixture. A page returned HTTP 503 on three attempts, the checkpoint stayed unchanged, and the next run recovered all seven test events. Incremental and full replay added zero duplicate events. The 0002-to-0003 upgrade, downgrade and re-upgrade succeeded. The developer ran the PostgreSQL 16 Compose suite at revision 0003. All nine tests passed in 2.49 seconds.

## Phase 2 - Excel inventory and combined suite

The developer ran the PostgreSQL 16 Compose suite with revision 0004 and reported 11 passing tests in 2.62 seconds. These include the 96-row inventory replay, distinct date/warehouse/product keys, header rejection, concurrent sales replay and CRM failure recovery. The transcript covers pytest. The hosted integration job passed at commit 3efce2d, including the three CLI replay checks. Sales and stock trace to original bytes via batch_id. CRM events trace to response bytes via page_id and then to the pipeline run.

## Phase 3 - Silver

The developer ran dbt Core 1.9.11 against PostgreSQL with demo verification enabled. Four views and sixteen tests passed in 0.74 seconds. The tests covered sales reconciliation, customer joins, inventory balances and the seeded totals. The image now targets the 1.11 series because the previous build reported deprecation. The local catalog run confirmed dbt Core 1.11.17 and dbt-postgres 1.10.0.

## Phase 3 - Gold

The developer's PostgreSQL output lists all eight Gold tables owned by hub_dbt. The 12 sales lines reconcile to EUR 24,905.36 across four invoices and 87 units. Independent decimal calculations from the ERP file matched all four regions. Available units were 3,446 on 1 January and 2,620 on 2 January 2026. Local dbt docs generation wrote catalog.json and discovered 12 models, 37 tests and 7 sources. The saved build_results.json confirms 12 successful models and 38 passing data tests including the optional demo totals. All three freshness checks passed in sources.json. Hosted artifact verification remains pending.
