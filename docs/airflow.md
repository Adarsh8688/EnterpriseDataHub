# Airflow infrastructure

Phase 4.5 passed 31 local Docker tests. Phase 4.6 requires live heartbeat
and login verification. The first business DAG belongs to Phase 4.7.

Use the official Apache Airflow 3.4.1 image with LocalExecutor and two task slots.
The scheduler launches local processes. The DAG processor parses the read-only
airflow/dags directory. The API server provides the UI and task execution API.
The init job migrates only the separate PostgreSQL 16 metadata store.
Task logs and metadata use separate named volumes. This local setup has no
warehouse access, Docker socket, broker or triggerer. Use synchronous tasks.
The business value is a separate scheduling history that survives restarts
without coupling scheduler maintenance to the reporting warehouse.

## Start in PowerShell from the repository root

~~~powershell
python scripts/configure_airflow.py
python scripts/check_airflow.py ConfigurationTests
$af = @('compose','--env-file','.env.airflow','-f','compose.airflow.yaml')
docker @af config --quiet
docker @af up -d --wait --wait-timeout 300
docker @af ps -a
python scripts/check_airflow.py
~~~

Expect airflow-init to exit with code zero. The other four services should
be healthy. The live test checks metadata, scheduler and DAG processor
individually. Open http://127.0.0.1:58080 and sign in as operator.
Copy the generated password locally without printing it.

~~~powershell
((Get-Content .env.airflow | Where-Object { $_ -like 'AF_UI_PASSWORD=*' }) -split '=',2)[1] | Set-Clipboard
~~~

Clear the clipboard after signing in. Never share credentials, environment
files or expanded Compose configuration. Keep .env.airflow private and
back it up securely. Do not regenerate keys for an existing metadata volume.
Simple Auth Manager is for local development. Do not expose this UI publicly.

Use docker @af stop to pause the stack. Repeat the up command to restart.
For failures inspect docker @af logs --tail 60 airflow-init airflow-api
airflow-scheduler airflow-processor and redact secrets before sharing.
The warehouse uses its original docker compose commands and its own volume.

## Apache references

- https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html
- https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/executor/local.html
- https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/auth-manager/simple/index.html
- https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/logging-monitoring/check-health.html

## Phase 4.7.1 - First manual DAG

Phase 4.6 was committed as c4093f9 after local heartbeat and login checks.
The manual DAG edh_quality_smoke verifies scheduling, LocalExecutor execution,
TaskFlow result passing and the distinction between rule holds and records.
It has no warehouse connection and never loads fixtures into Bronze.

From the repository root with the Airflow stack running:

~~~powershell
python scripts/test_airflow_smoke.py -v
python scripts/run_airflow_smoke.py
~~~

The DAG directory is already mounted. Discovery can take several minutes.
The helper waits for discovery and triggers one run with a unique ID.
Each invocation creates a new run. Use --probe to check discovery alone.
The sample passes three synthetic holds to aggregate. Two holds share the same
batch and record. A third has the same row number in another batch. The verify
task must see exactly three holds and two records. Require success for the
run and all three tasks. No schedule is enabled and no other DAG is triggered.

If a task fails, inspect the run ID and task logs at http://127.0.0.1:58080.
If discovery times out, check import errors and the processor logs. If a
run times out it may still be active. Inspect it before starting a new one.

## Phase 4.7.2 - Read-only warehouse connection

The first manual smoke DAG passed all three tasks. The optional monitoring
overlay connects the LocalExecutor scheduler to the warehouse on a dedicated
internal network. Only this service receives the hub_status password as a
Compose secret. The Airflow metadata database remains separate. Only trusted
DAG authors should have write access to this project because all tasks on
this scheduler share its access. PostgreSQL is not published to the host.

Use these commands from EnterpriseDataHub. Pause other loads first because
adding a network can recreate the database container with its existing volume.
For a custom warehouse Compose project, set EDH_PROJECT to its actual name.

~~~powershell
python scripts/test_warehouse_link.py -v
docker compose up -d --wait api
$af = @('compose','--env-file','.env','--env-file','.env.airflow','-f','compose.airflow.yaml','-f','compose.airflow-monitor.yaml')
docker @af up -d --wait --wait-timeout 300
python scripts/check_airflow.py -v
python scripts/run_airflow_smoke.py --warehouse
~~~

Use the overlay on subsequent Airflow starts. The manual check validates
the database, role, transaction read-only setting, restricted privileges,
revision 0009 and expected source names. It returns no credentials or payloads.
A future migration must update the expected revision. This test establishes
connectivity only. It does not evaluate freshness or launch ingestion.

## Phase 4.7.3 - Manual three-source ingestion

The Phase 4.7.2 read-only check passed. The optional ingestion overlay now
grants the LocalExecutor scheduler access to the hub_ingest secret. Any DAG
executed there can read it. Use only trusted DAGs. Other Airflow services
receive neither warehouse password. The new internal network connects only
the scheduler and CRM simulator. The scheduler image installs the existing
Python 3.12 project in a separate virtual environment.

Start from the repository root with the usual warehouse project name.
The CRM simulator can be recreated when attaching the new network.
Do not start a build during another active Airflow run.

~~~powershell
python scripts/test_airflow_ingest.py -v
docker compose --profile ingestion up -d --build --wait api crm-source
$af = @('compose','--env-file','.env','--env-file','.env.airflow','-f','compose.airflow.yaml','-f','compose.airflow-monitor.yaml','-f','compose.airflow-ingest.yaml')
docker @af build airflow-scheduler
docker @af up -d --wait --wait-timeout 300
python scripts/check_airflow.py -v
python scripts/run_airflow_smoke.py --warehouse
python scripts/run_airflow_smoke.py --ingest
~~~

Use all three Compose files on subsequent Airflow starts. The manual edh_ingest
DAG has three independent tasks sharing two slots. It reads the bundled ERP
CSV, generates the same seeded inventory workbook used by the CLI and polls
the simulated CRM incrementally. A zero-event poll is valid. Each loader
records its own run and commits independently. The DAG does not roll back
other feeds when one fails. Replaying the same file reuses its Bronze batch.
A second invocation starts a new DAG run. Check the existing run in Airflow
before restarting after a terminal interruption.

Verify all three task states and the latest pipeline_runs by source. Check
the quality API for held records. Success alone does not certify quality
or refresh reporting marts. Quality gates and dbt follow in later milestones.

## Phase 4.7.4 - Source quality gate

All three loaders passed their first live orchestration run. The new quality_gate
waits for all three loaders. It requires positive file row counts, an initialized
CRM cursor and some quality evidence for every source. A CRM poll with zero
new events is valid. The hub_status read-only query checks source-wide totals,
not individual batches. Any open incident or active hold for those sources
blocks downstream work. Resolved incidents and old failed pipeline runs alone
do not block the gate. The gate does not undo committed loads or release holds.

Run python scripts/test_airflow_ingest.py -v and then
python scripts/run_airflow_smoke.py --ingest. The runner waits for the four-task
definition. Inspect quality_gate logs on failure and reconcile incidents and holds
before retrying. No dbt tasks are included in this milestone.

## Phase 4.7.5 - dbt after the quality gate

The four-task Phase 4.7.4 run succeeded. The manual edh_ingest DAG now
continues from quality_gate to dbt_freshness and then dbt_build. Both tasks
require successful upstream results. The gate uses source-wide monitoring.
A freshness warning stops this demo pipeline. Build uses verify_demo=true
and requires the fixture reconciliation, at least 12 models and 38 tests.
These are synthetic portfolio expectations. Change them for other datasets.

Rebuild the scheduler with the three Compose files listed in Phase 4.7.3.
The scheduler now receives the hub_dbt password as a Compose secret. Only
trusted DAG and dbt authors may edit code mounted there. dbt runs in a separate
Python environment using Core 1.11.17 and dbt-postgres 1.10.0. The regular
dbt service continues to use host db. Airflow uses edh-warehouse.

Each task copies the read-only project to a fresh temporary directory,
validates its own JSON results and returns counts. Task artifacts are discarded.
The manual verification script still generates persistent documentation.
Do not run a separate build concurrently. A failed dbt build may already have
materialized some relations. It does not roll back ingestion or the entire warehouse.

Run python -m unittest discover -s scripts -p 'test_*.py' -v followed by
python scripts/run_airflow_smoke.py --ingest after rebuilding. Confirm six
successful tasks and inspect the two dbt return values in Airflow.

## Phase 4.7.6 - Retry and recovery

All six tasks passed locally in Phase 4.7.5. Only ingestion tasks have automatic
Airflow retries. Each has two additional attempts with exponential backoff
starting from a 30-second setting and capped at two minutes. The entire DAG
still has a 12-minute deadline. The CRM HTTP client already tries a request up
to three times within a load. An unsuccessful page can therefore be requested
up to nine times across attempts.

The loader adapter returns 75 for known transient HTTP, network and SQLSTATE
errors. Other loader exit codes bypass retries. Input format failures, quality
holds and dbt failures need inspection. An interrupted or timed-out process may
leave a running registry entry. Check pipeline_runs before manual recovery.
Keep the original batch and replay with the same bytes. CRM uses the last
committed cursor. Do not remove historical failed runs or reset volumes.

Run python scripts/run_airflow_smoke.py --recovery to trigger a synthetic
first-attempt failure. Expect temporary_failure to succeed on attempt two
and confirm_recovery on attempt one. The drill does not touch the warehouse.
Then run python scripts/run_airflow_smoke.py --ingest for the normal path.
After a persistent failure, fix its cause and clear only the failed task and
affected downstream tasks in the Airflow UI. Check all six states and the
quality API before considering the refresh complete.

## Phase 4.7.7 - Daily scheduling and monitoring

Phase 4.7.6 passed the retry drill and normal six-task run. The business DAG
defaults to manual execution. To opt in, set EDH_DAILY=true in .env.airflow
or set $env:EDH_DAILY = 'true' for this PowerShell session. Recreate the
scheduler and DAG processor with all three Compose files from Phase 4.7.3.
Keep the warehouse and CRM simulator running. The schedule is 06:00 Europe/Berlin,
including daylight saving changes. No backlog replay is requested and only
one active run is allowed. A scheduler restart may evaluate a due run.
The smoke, recovery and connectivity DAGs remain manual.

Run python scripts/monitor_pipeline.py --require-daily after parsing. The JSON
shows the Airflow timetable, next run, latest trigger, task states, durations
and attempt numbers. Exit zero requires an unpaused DAG and a complete
successful latest run. The daily flag also checks the cron and next run.
The latest run may be manual. Verify trigger=scheduled after the first timer
fires. This script reports status only and does not send notifications.

To revert, set EDH_DAILY=false and recreate the same two services. Changing
a shell variable alone does not update a running container. The API port
override HUB_API_PORT=18001 belongs in the warehouse .env if Windows blocks
58001. It is independent of Airflow port 58080.

## Phase 4.8 - End-to-end acceptance

Phase 4.7.7 monitoring confirmed the Berlin daily schedule and a successful
manual six-task execution. A scheduled run requires separate evidence.
Keep automatic scheduling off on disposable CI runners to avoid a timer
interfering with the two controlled manual runs.

On a running demo with two completed ingestion runs, use these read-only
checks in PowerShell. Substitute the current host API port when necessary.

~~~powershell
python scripts/verify_phase4.py --port 18001 --require-daily
Get-Content -Raw scripts/verify_gold.sql | docker compose exec -T db psql -X -v ON_ERROR_STOP=1 -U postgres -d enterprisehub
~~~

The verifier checks DAG imports, task states, distinct pipeline run IDs,
unchanged batch IDs, incremental CRM behaviour, dbt counts and the clean
demo quality endpoints. The two latest runs must be consecutive successes
on unchanged fixtures. The static stock, sales and customer expectations
are demo-specific. The SQL compares Gold facts and reporting marts and
raises an error on mismatch. The API checks alone cannot prove Gold totals.

The separate Airflow acceptance workflow uses generated local credentials
on a disposable runner. It checks the retry drill and replay without sharing
the developer warehouse. Require both Foundation and Airflow acceptance to
pass for the same commit before signing off Phase 4. No production data or
live credentials are needed.
