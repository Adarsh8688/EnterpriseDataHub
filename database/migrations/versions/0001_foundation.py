"""Create warehouse boundaries and a minimal source and run registry."""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    for schema in ("platform", "bronze", "silver", "gold"):
        op.execute(f"CREATE SCHEMA {schema}")
    op.execute("""
        CREATE TABLE platform.data_sources (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name text UNIQUE NOT NULL CHECK (length(trim(name)) > 0),
            kind text NOT NULL CHECK (kind IN ('csv','xlsx','rest','postgres')),
            created_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    op.execute("""
        CREATE TABLE platform.pipeline_runs (
            id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_id bigint NOT NULL REFERENCES platform.data_sources(id),
            started_at timestamptz NOT NULL DEFAULT now(),
            finished_at timestamptz,
            status text NOT NULL CHECK (status IN ('running','succeeded','failed')),
            CHECK ((status = 'running') = (finished_at IS NULL)),
            CHECK (finished_at >= started_at)
        )
    """)
    op.execute("CREATE INDEX runs_source_time ON platform.pipeline_runs(source_id, started_at DESC)")
    op.execute("GRANT SELECT ON public.alembic_version TO hub_status")


def downgrade() -> None:
    op.execute("DROP TABLE platform.pipeline_runs")
    op.execute("DROP TABLE platform.data_sources")
    for schema in ("gold", "silver", "bronze", "platform"):
        op.execute(f"DROP SCHEMA {schema}")
