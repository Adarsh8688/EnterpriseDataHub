#!/bin/sh
set -eu
psql --set=ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv status_password STATUS_PASSWORD
CREATE ROLE hub_status LOGIN PASSWORD :'status_password';
REVOKE TEMPORARY ON DATABASE enterprisehub FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
