# Power BI Desktop connection

Phase 4 passed local Gold reconciliation and both CI workflows on commit
317160b. Phase 5.1 introduces the reporting login and a desktop-only port.
This is a local synthetic demo. Do not expose the port on a LAN or use
production credentials. PostgreSQL authentication is still required for
all roles on the published port. The port itself is not role-specific.

## Windows setup

Run these commands in the repository root outside a scheduled refresh.
The warehouse container may restart to publish the port. The named database
volume and Airflow metadata are retained. The API port override below is
for Windows hosts where 58001 is unavailable.

~~~powershell
$env:HUB_API_PORT = '18001'
python scripts/configure.py
$bi = @('compose','-f','docker-compose.yml','-f','compose.powerbi.yaml')
docker @bi --profile ingestion up -d --build --wait api crm-source
Invoke-RestMethod http://127.0.0.1:18001/ready
docker @bi --profile analytics run --build --rm dbt build --vars '{verify_demo: true}'
.\scripts\check_powerbi.ps1
~~~

Expect revision 0010. The SQL test verifies access to eight Gold relations
after dbt rebuilds them and denies schema access to Bronze, Silver and
platform. The PowerShell helper uses the local PostgreSQL client. If the
port is busy set POWERBI_PORT in the ignored .env file and use that value.
Use the same overlay on later warehouse starts. Running the base Compose
file alone can recreate the database container without the host port.
The Airflow Compose commands are unchanged.

## Import

In Power BI Desktop select Get data, PostgreSQL database. Use server
127.0.0.1:15432 and database enterprisehub. Select Import and Database
authentication with username hub_powerbi. Copy the generated password
locally using .\scripts\check_powerbi.ps1 -CopyPassword. After pasting,
run Set-Clipboard -Value "Cleared". Keep the password out of queries,
screenshots, Git and reports. The stock local PostgreSQL container has no
TLS certificate configured. Use only a trusted local machine for this demo.
Require verified TLS before using any remote database.

In Navigator choose gold.dim_date, gold.dim_customer, gold.dim_product,
gold.dim_warehouse, gold.fact_sales and gold.fact_inventory. Leave monthly_sales
and daily_stock for reconciliation to avoid mixing grains. Check 12 sales
lines and 96 inventory snapshots. The inventory fact contains two dates.
Do not sum stock across dates. Refresh the import after the pipeline runs.

The existing dbt models retain their names. Only the eight named models
receive reporting SELECT grants. A new model requires a separate review.
The API and ingestion roles receive no reporting credentials. A downgrade
requires disconnecting the desktop, restoring the matching dbt configuration
and migrating back. No downgrade is required for ordinary restarts.
