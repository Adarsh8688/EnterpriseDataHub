"""Grant the desktop reporting role access to audited Gold relations only."""
import os

from alembic import op
from psycopg import sql

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

TABLES = (
    "dim_customer", "dim_date", "dim_product", "dim_warehouse",
    "fact_inventory", "fact_sales", "daily_stock", "monthly_sales",
)


def change_access(grant: bool) -> None:
    for table in TABLES:
        command = (f"GRANT SELECT ON gold.{table} TO hub_powerbi" if grant
                   else f"REVOKE SELECT ON gold.{table} FROM hub_powerbi")
        op.execute(f"""
            DO $$
            BEGIN
                IF to_regclass('gold.{table}') IS NOT NULL THEN
                    {command};
                END IF;
            END $$;
        """)


def upgrade() -> None:
    db = op.get_bind().connection.driver_connection
    password = os.environ["POWERBI_PASSWORD"]
    if len(password) < 32:
        raise ValueError("Generate a strong POWERBI_PASSWORD with scripts/configure.py")
    verifier = db.pgconn.encrypt_password(password.encode(), b"hub_powerbi", b"scram-sha-256").decode()
    db.execute(sql.SQL("CREATE ROLE hub_powerbi LOGIN CONNECTION LIMIT 12 PASSWORD {}").format(
        sql.Literal(verifier)
    ))
    op.execute("ALTER ROLE hub_powerbi SET default_transaction_read_only = on")
    op.execute("ALTER ROLE hub_powerbi SET statement_timeout = '60s'")
    op.execute("GRANT USAGE ON SCHEMA gold TO hub_powerbi")
    change_access(True)


def downgrade() -> None:
    change_access(False)
    op.execute("REVOKE USAGE ON SCHEMA gold FROM hub_powerbi")
    op.execute("DROP ROLE hub_powerbi")
