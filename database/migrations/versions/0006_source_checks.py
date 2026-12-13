"""Expose only the latest successful poll time per MVP source to dbt."""
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

FEEDS = ("erp_sales", "crm_customers", "warehouse_inventory")


def upgrade() -> None:
    for feed in FEEDS:
        op.execute(f"""
            CREATE VIEW platform.{feed}_freshness AS
            SELECT coalesce(max(r.finished_at), timestamptz '1970-01-01 00:00:00+00') AS checked_at
            FROM platform.pipeline_runs r
            JOIN platform.data_sources s ON s.id = r.source_id
            WHERE s.name = '{feed}' AND r.status = 'succeeded'
        """)
        op.execute(f"GRANT SELECT ON platform.{feed}_freshness TO hub_dbt")


def downgrade() -> None:
    for feed in FEEDS:
        op.execute(f"DROP VIEW platform.{feed}_freshness")
