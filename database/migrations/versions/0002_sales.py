"""Store immutable CSV batches and their source records."""
import os

from alembic import op
from psycopg import sql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    db = op.get_bind().connection.driver_connection
    verifier = db.pgconn.encrypt_password(
        os.environ["INGEST_PASSWORD"].encode(), b"hub_ingest", b"scram-sha-256"
    ).decode()
    db.execute(sql.SQL("CREATE ROLE hub_ingest LOGIN PASSWORD {}").format(sql.Literal(verifier)))
    op.execute("INSERT INTO platform.data_sources(name, kind) VALUES ('erp_sales', 'csv') ON CONFLICT (name) DO NOTHING")
    op.execute("""
        CREATE TABLE platform.ingestion_batches (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_id bigint NOT NULL REFERENCES platform.data_sources,
            run_id bigint NOT NULL UNIQUE REFERENCES platform.pipeline_runs,
            sha256 char(64) NOT NULL,
            filename text NOT NULL,
            original_bytes bytea NOT NULL,
            ingested_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE(source_id, sha256)
        )
    """)
    op.execute("""
        CREATE TABLE bronze.sales_records (
            batch_id bigint NOT NULL REFERENCES platform.ingestion_batches,
            record_number integer NOT NULL CHECK (record_number >= 1),
            payload jsonb NOT NULL,
            PRIMARY KEY(batch_id, record_number)
        )
    """)
    op.execute("GRANT USAGE ON SCHEMA platform, bronze TO hub_ingest")
    op.execute("GRANT SELECT ON platform.data_sources TO hub_ingest")
    op.execute("GRANT SELECT, INSERT ON platform.ingestion_batches, platform.pipeline_runs, bronze.sales_records TO hub_ingest")
    op.execute("GRANT UPDATE(status, finished_at) ON platform.pipeline_runs TO hub_ingest")


def downgrade() -> None:
    op.execute("DROP TABLE bronze.sales_records, platform.ingestion_batches")
    op.execute("REVOKE ALL ON platform.pipeline_runs, platform.data_sources FROM hub_ingest")
    op.execute("REVOKE UPDATE(status, finished_at) ON platform.pipeline_runs FROM hub_ingest")
    op.execute("REVOKE USAGE ON SCHEMA platform, bronze FROM hub_ingest")
    op.execute("DROP ROLE hub_ingest")
    op.execute("DELETE FROM platform.data_sources WHERE name='erp_sales' AND id NOT IN (SELECT source_id FROM platform.pipeline_runs)")
