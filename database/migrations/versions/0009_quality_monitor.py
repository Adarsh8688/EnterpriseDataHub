"""Read-only, source-level quality monitoring."""
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE VIEW platform.quality_monitor AS
        WITH metrics AS (
            SELECT q.source_id, count(*) AS quality_results,
                   sum(q.checked_count) AS checks_performed,
                   sum(q.failed_count) AS failed_checks,
                   max(q.checked_at) AS last_checked_at,
                   count(i.result_id) AS total_incidents,
                   count(i.result_id) FILTER (WHERE i.resolved_at IS NULL) AS open_incidents
            FROM platform.quality_scores q
            LEFT JOIN platform.quality_incidents i ON i.result_id=q.result_id
            GROUP BY q.source_id
        ), holds AS (
            SELECT q.source_id, count(*) AS active_holds,
                   count(DISTINCT (q.batch_id,q.page_id,h.record_key)) AS held_records
            FROM platform.quality_quarantine h
            JOIN platform.quality_scores q ON q.result_id=h.result_id
            WHERE h.released_at IS NULL
            GROUP BY q.source_id
        )
        SELECT s.name AS source,
               coalesce(m.quality_results,0) AS quality_results,
               coalesce(m.checks_performed,0) AS checks_performed,
               coalesce(m.failed_checks,0) AS failed_checks,
               round(100.0 * (m.checks_performed-m.failed_checks)
                     / nullif(m.checks_performed,0),2) AS quality_percentage,
               m.last_checked_at,
               coalesce(m.total_incidents,0) AS total_incidents,
               coalesce(m.open_incidents,0) AS open_incidents,
               coalesce(h.active_holds,0) AS active_holds,
               coalesce(h.held_records,0) AS held_records
        FROM platform.data_sources s
        LEFT JOIN metrics m ON m.source_id=s.id
        LEFT JOIN holds h ON h.source_id=s.id
    """)
    op.execute("GRANT USAGE ON SCHEMA platform TO hub_status")
    op.execute("GRANT SELECT ON platform.quality_monitor TO hub_status")


def downgrade() -> None:
    op.execute("DROP VIEW platform.quality_monitor")
    op.execute("REVOKE USAGE ON SCHEMA platform FROM hub_status")
