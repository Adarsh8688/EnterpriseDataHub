"""Archive CRM response pages and index immutable source events."""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("INSERT INTO platform.data_sources(name, kind) VALUES ('crm_customers','rest') ON CONFLICT (name) DO NOTHING")
    op.execute("""
        CREATE TABLE bronze.crm_pages (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            run_id bigint NOT NULL REFERENCES platform.pipeline_runs,
            after_event bigint NOT NULL CHECK (after_event >= 0),
            sha256 char(64) NOT NULL UNIQUE,
            response_bytes bytea NOT NULL,
            ingested_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE bronze.crm_events (
            event_id bigint PRIMARY KEY CHECK (event_id > 0),
            page_id bigint NOT NULL REFERENCES bronze.crm_pages,
            payload jsonb NOT NULL
        )
    """)
    op.execute("GRANT SELECT, INSERT ON bronze.crm_pages, bronze.crm_events TO hub_ingest")


def downgrade() -> None:
    op.execute("DROP TABLE bronze.crm_events, bronze.crm_pages")
    op.execute("DELETE FROM platform.data_sources WHERE name='crm_customers' AND id NOT IN (SELECT source_id FROM platform.pipeline_runs)")
