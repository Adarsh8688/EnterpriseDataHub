# Deployment and recovery checks

Use the two GitHub Actions runs for the same commit. The links below refer to
`f8c0a67`. For a newer release candidate, match both runs to its full commit SHA
and check that each required step completed successfully.

| Check | Evidence to inspect |
| --- | --- |
| [Foundation #37](https://github.com/Adarsh8688/EnterpriseDataHub/actions/runs/50472879608) | Start a fresh Compose stack, apply migrations, run tests and check the migration revision after restarting with the same database volume. |
| [Airflow acceptance #21](https://github.com/Adarsh8688/EnterpriseDataHub/actions/runs/50472879456) | Initialize Airflow, check warehouse connectivity, run the retry drill, run ingestion twice and reconcile Gold data. |

The workflows use separate runners. A restart checks persistence while the volume
exists. Restoring a lost volume from backup requires a separate rehearsal.

## Retry drill

The [smoke runner](../scripts/run_airflow_smoke.py) uses the isolated
`edh_retry_drill` DAG for `--recovery`. The expected attempt counts are two for
`temporary_failure` and one for `confirm_recovery`. A successful manual run of
`edh_ingest` alone cannot demonstrate automatic retries.

## Investigate a failed daily load

1. Open the failed scheduled run in Airflow. Record its run ID, the first failed
   task and the error from its logs. Keep credentials and raw customer data out of notes.
2. Check the affected source and correct the cause before replaying. If necessary,
   use [source activity](../scripts/source_activity.sql) to compare the latest
   attempt, most recent success and last quality check.
3. Trigger one manual run of `edh_ingest`. Confirm that all three loaders,
   `quality_gate`, `dbt_freshness` and `dbt_build` succeed.
4. From the configured local demo, run `python scripts/check_readiness.py`.
   Confirm exit code zero and all nine checks passing. Investigate any failed
   check before declaring the demo ready.
5. Verify the next scheduled run independently. Record the run type and timestamp.

On 19 December 2026 the local 10:30 IST scheduled run failed. The 15:05 IST
manual run completed all six tasks in 17 seconds. The failure cause and the
next scheduled result remain unverified.
