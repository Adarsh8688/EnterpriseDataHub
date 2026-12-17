"""Read-only API access to the four Gold inputs. dbt reapplies grants on rebuild."""
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None

TABLES = ("fact_sales", "fact_inventory", "dim_customer", "dim_warehouse")


def _permissions(grant: bool) -> None:
    for name in TABLES:
        command = (f"GRANT SELECT ON gold.{name} TO hub_status" if grant
                   else f"REVOKE SELECT ON gold.{name} FROM hub_status")
        op.execute(f"""
            DO $$
            BEGIN
                IF to_regclass('gold.{name}') IS NOT NULL THEN
                    {command};
                END IF;
            END $$;
        """)


def upgrade() -> None:
    op.execute("GRANT USAGE ON SCHEMA gold TO hub_status")
    _permissions(True)


def downgrade() -> None:
    _permissions(False)
    op.execute("REVOKE USAGE ON SCHEMA gold FROM hub_status")
