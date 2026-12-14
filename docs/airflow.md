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
