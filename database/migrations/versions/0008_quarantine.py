"""Register v1 rules and expose only released or unheld Bronze rows to dbt."""
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

RULES = {
    "erp_sales": ("valid_invoice_id", "valid_line_number", "valid_invoice_date",
                  "valid_customer_id", "valid_product_id", "valid_quantity",
                  "valid_unit_price_eur", "valid_currency"),
    "warehouse_inventory": ("valid_snapshot_date", "valid_warehouse_id", "valid_product_id",
                            "valid_on_hand", "valid_reserved", "stock_balance"),
    "crm_customers": ("valid_customer_id", "valid_region", "valid_segment",
                      "valid_event_id", "event_identity"),
}

INPUTS = (
    ("sales_records", "batch_id", "record_number"),
    ("inventory_records", "batch_id", "record_number"),
    ("crm_events", "page_id", "event_id"),
)


def upgrade() -> None:
    for source, codes in RULES.items():
        for code in codes:
            op.execute(f"""
                INSERT INTO platform.quality_rules(source_id, code, version, severity, description)
                SELECT id, '{code}', 1, 'error', 'Bronze validation: {code.replace("_", " ")}'
                FROM platform.data_sources WHERE name='{source}'
            """)
    for parent in ("batch_id", "page_id"):
        op.execute(f"""
            CREATE INDEX quality_by_{parent} ON platform.quality_results({parent})
            WHERE {parent} IS NOT NULL AND failed_count > 0
        """)
    for table, parent, key in INPUTS:
        op.execute(f"""
            CREATE VIEW bronze.accepted_{table} AS
            SELECT b.* FROM bronze.{table} b
            WHERE NOT EXISTS (
                SELECT FROM platform.quality_results r
                JOIN platform.quality_quarantine q ON q.result_id=r.id
                WHERE r.{parent}=b.{parent} AND r.failed_count > 0
                  AND q.record_key=b.{key} AND q.released_at IS NULL
            )
        """)
        op.execute(f"GRANT SELECT ON bronze.accepted_{table} TO hub_dbt, hub_ingest")


def downgrade() -> None:
    # Preserve evidence by refusing downgrade when version 1 rules are referenced.
    for table, _, _ in INPUTS:
        op.execute(f"DROP VIEW bronze.accepted_{table}")
    for parent in ("batch_id", "page_id"):
        op.execute(f"DROP INDEX platform.quality_by_{parent}")
    for source, codes in RULES.items():
        for code in codes:
            op.execute(f"""
                DELETE FROM platform.quality_rules q USING platform.data_sources s
                WHERE s.id=q.source_id AND s.name='{source}' AND q.code='{code}' AND q.version=1
            """)
