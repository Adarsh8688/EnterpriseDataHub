"""Warehouse inventory workbook records."""
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO platform.data_sources(name, kind)
        VALUES ('warehouse_inventory','xlsx') ON CONFLICT (name) DO NOTHING
    """)
    op.execute("""
        CREATE TABLE bronze.inventory_records (
            batch_id bigint NOT NULL REFERENCES platform.ingestion_batches,
            record_number integer NOT NULL CHECK (record_number > 0),
            payload jsonb NOT NULL,
            PRIMARY KEY (batch_id, record_number)
        )
    """)
    op.execute("GRANT SELECT, INSERT ON bronze.inventory_records TO hub_ingest")


def downgrade() -> None:
    op.execute("DROP TABLE bronze.inventory_records")
    op.execute("""
        DELETE FROM platform.data_sources WHERE name='warehouse_inventory'
        AND id NOT IN (SELECT source_id FROM platform.pipeline_runs)
    """)
