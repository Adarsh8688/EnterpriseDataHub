"""Restrict the transformation login to analytical schemas and source columns."""
import os

from alembic import op
from psycopg import sql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    db = op.get_bind().connection.driver_connection
    verifier = db.pgconn.encrypt_password(
        os.environ["DBT_PASSWORD"].encode(), b"hub_dbt", b"scram-sha-256"
    ).decode()
    db.execute(sql.SQL("CREATE ROLE hub_dbt LOGIN PASSWORD {}").format(sql.Literal(verifier)))
    op.execute("GRANT USAGE ON SCHEMA bronze, platform TO hub_dbt")
    op.execute("GRANT USAGE, CREATE ON SCHEMA silver, gold TO hub_dbt")
    op.execute("GRANT SELECT ON bronze.sales_records, bronze.inventory_records, bronze.crm_events TO hub_dbt")
    op.execute("GRANT SELECT(id, filename, ingested_at, sha256) ON platform.ingestion_batches TO hub_dbt")


def downgrade() -> None:
    op.execute("REVOKE SELECT(id, filename, ingested_at, sha256) ON platform.ingestion_batches FROM hub_dbt")
    op.execute("REVOKE SELECT ON bronze.sales_records, bronze.inventory_records, bronze.crm_events FROM hub_dbt")
    op.execute("REVOKE ALL ON SCHEMA bronze, platform, silver, gold FROM hub_dbt")
    op.execute("DROP ROLE hub_dbt")
