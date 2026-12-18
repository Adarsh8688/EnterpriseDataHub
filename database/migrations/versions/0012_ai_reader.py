"""Define the AI permission group independently of any runtime login."""
from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

MARTS = ("monthly_sales", "daily_stock")


def _access(grant: bool) -> None:
    for mart in MARTS:
        command = (f"GRANT SELECT ON gold.{mart} TO hub_ai_reader" if grant
                   else f"REVOKE SELECT ON gold.{mart} FROM hub_ai_reader")
        op.execute(f"""
            DO $$
            BEGIN
                IF to_regclass('gold.{mart}') IS NOT NULL THEN
                    {command};
                END IF;
            END $$;
        """)


def upgrade() -> None:
    op.execute("CREATE ROLE hub_ai_reader NOLOGIN NOSUPERUSER NOCREATEDB "
               "NOCREATEROLE NOREPLICATION NOBYPASSRLS")
    op.execute("GRANT USAGE ON SCHEMA gold TO hub_ai_reader")
    _access(True)


def downgrade() -> None:
    _access(False)
    op.execute("REVOKE USAGE ON SCHEMA gold FROM hub_ai_reader")
    op.execute("DROP ROLE hub_ai_reader")
