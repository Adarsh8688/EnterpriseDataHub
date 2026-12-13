# Product requirements and release scope

## Business decision

A sales manager at the fictional Nordwerk Distribution wants to explain a change in northern German revenue while a warehouse manager checks stock. Both should be able to trace their figures to accepted source records and the last successful refresh. Engineers need the rejected rows and reasons before they can correct upstream systems. The portfolio will demonstrate this workflow with reproducible data and measured outcomes.

## Delivery boundaries

The first MVP covers sales, customers and inventory for one company in EUR. The three feeds are ERP invoice-line CSV, a paginated simulated CRM REST service and warehouse stock Excel workbooks. A seeded generator supplies matching identifiers, stable dates and labelled defects. A public dataset decision precedes Phase 2 ingestion. The candidate is Microsoft's Wide World Importers as a primary reference for sales, purchasing and stock. Confirm licence, version, attribution and the German mapping before importing or distributing public records. Keep public IDs separate from generated fixtures.

The portfolio release extends the same warehouse to procurement, shipments, returns, finance, Power BI and five governed agent workflows. The reporting demonstration includes a supplier-feed failure and a human-approved retry. Azure and ExecuSeal are conditional on a stable local release and an available integration contract.

## Functional requirements and evidence

| Capability | Acceptance example | Business user and value |
|---|---|---|
| Source management and ingestion | Register each feed, test availability, capture schema and batch IDs, paginate CRM, retry transient reads and rerun a batch without duplicating sales | Engineer can recover a failed import |
| Validation and traceability | A seeded missing customer, duplicate and negative quantity each produce the expected rule ID and quarantine record. Accepted + quarantined input counts reconcile | Quality analyst explains a change in pass rate |
| Warehouse and metrics | dbt builds tested monthly regional revenue and stock snapshots. A sampled invoice and a warehouse total reconcile to the fixture manifest | Analyst can defend a figure |
| BI | Sales and inventory views show period, unit, last successful refresh and drill-down. English and German labels render the same numbers | Manager reviews stock and sales across departments |
| Analyst agent | A supported question returns a bounded table, executed query, period and data timestamp. An unsupported question returns a reason. Regional decline is decomposed by product contribution | Analyst can reproduce the answer |
| Access and audit | Authenticated identities receive role-limited tools. SQLGlot checks an explicit query policy and a separate DB identity can read only approved Gold columns. Denied actions and tool calls produce sanitised evidence | Auditor reviews access |
| Operations and delivery | Airflow schedules the feeds, records failures and safely retries. Docker Compose starts the stack and pull requests run the acceptance tests | Platform engineer can reproduce a release |

## Non-functional requirements

- **Correctness.** Use exact decimals and explicit grain. Count order IDs distinctly. Sum inventory within one snapshot date. Test for double counting when dimensions change.
- **Reliability.** Commit an ingestion checkpoint only after accepted and rejected rows are durable. Exercise duplicate delivery, interrupted batches and concurrent retries.
- **Security and privacy.** Keep secrets outside Git. Separate migration, ingestion and read-only service identities. Minimise personal fields, record access, document retention by dataset and test deletion against derived copies. External model use requires an explicit data boundary.
- **Observability.** Carry source, batch, run and rule IDs through validation. Capture durations, freshness, quarantine counts and agent tool decisions.
- **Performance.** Publish seeded small, medium and large profiles, versions and hardware. Measure records/s, p50/p95 query latency and reconciliation errors against the same snapshot. Set operational targets after measuring the baseline.
- **Localisation.** Store event instants as timestamptz. Derive business dates in Europe/Berlin, include DST boundary tests, format de-DE amounts in EUR and select holiday calendars by federal state.
- **Maintainability.** Version database changes and metric definitions. Run CI on clean PostgreSQL and document failure recovery. Record each benchmark as a simulation.

## Role boundaries in the release

Administrators configure identities and sources. Engineers run pipelines. Quality analysts investigate quarantine. Business analysts query permitted marts. Managers read dashboards and reports. Auditors inspect authorised evidence. A sensitive retry needs a scoped, expiring, single-use approval tied to its action and requester.

## Engineering priorities and acceptance evidence

All nine components are in scope. Use the same sales and stock workflow across them so every consumer reconciles to the same warehouse figures.

| Priority | Component | Deliverable and acceptance evidence |
|---|---|---|
| P0 | SQL and data modelling | Declare invoice-line and daily product/warehouse snapshot grains. Enforce unique keys and dimension relationships. Prove a dimension join preserves the sales total. |
| P0 | ETL and ingestion | Load ERP CSV, paginated CRM REST and warehouse Excel. Replay a batch and interrupt one load. Verify stable row counts, raw payloads and recoverable checkpoints. |
| P0 | PostgreSQL and dbt | Implement Silver and Gold models, central KPI SQL, freshness checks and dbt tests. Reconcile monthly regional revenue to the fixture manifest. |
| P0 | Data quality | Seed duplicates, missing references and invalid quantities. Check rule IDs, quarantine counts and accepted totals against expected outcomes. |
| P0 | Airflow | Schedule the validated pipeline, observe a deliberate source failure, then recover with traceable task and batch IDs. |
| P1 | Power BI dashboards | Deliver a Power BI report for sales and inventory. Test date, region and warehouse filters and compare displayed values to Gold queries. |
| P1 | FastAPI | Keep the existing service checks. Add paginated, authorised analytics and operational routes and test their OpenAPI contract. |
| P1 | AI SQL Analyst Agent | Return authorised Gold results, bounded SQL, source time and metric provenance. Check benchmark answers against independently computed fixture values. |
| P1 | Security and testing | Enforce least privilege throughout development, test failure and replay paths in CI, then verify user roles, audited queries and approval controls before release. |

### Phase acceptance

| Phase | Evidence required to advance | Portfolio roles |
|---|---|---|
| 1 Foundation | Start clean Postgres and API, apply migration twice, run live tests and pass CI on the repository | Python Backend Developer, Junior Data Platform Engineer |
| 2 Sources | Three feeds complete full load and replay, checkpoints survive a failed page, raw input can be traced by batch | Data Engineer |
| 3 Warehouse | Fact keys unique at their grain, foreign keys resolve, dbt freshness and reconciliation tests pass | Analytics Engineer, BI Developer |
| 4 Quality and scheduling | Scheduled run and deliberate failure recorded, seeded defects reconciled by rule, recovery demonstrated | Data Quality Analyst, Data Engineer |
| 5 BI | Sales and inventory figures agree across API, dashboard and independent fixture calculation, Power BI report opens against Gold | BI Analyst, Data Analyst |
| 6 Agents | Versioned questions evaluated against expected tools and numbers, timestamps and provenance returned, unsupported questions recorded | AI Agent Developer |
| 7 Governance | Role, read-only SQL, approval expiry and replay tests pass. Auditor can reconstruct a retry | AI Engineer, Python Backend Developer |
| 8 Release | Clean deployment, measured benchmark, recovery rehearsal, observability and recorded interview walkthrough | Data Platform Engineer, Junior Cloud Data Engineer |

Basic authentication and SQL authorisation are prerequisites for exposing business data in the MVP. Phase 7 extends them to approval workflows and detailed audit evidence.
