"""Provision an isolated report login without granting direct table access."""
import os

from alembic import op
from psycopg import sql

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    secret = os.environ["AI_PASSWORD"]
    if len(secret) < 32:
        raise ValueError("Generate AI_PASSWORD with scripts/configure.py")
    db = op.get_bind().connection.driver_connection
    verifier = db.pgconn.encrypt_password(secret.encode(), b"hub_ai_runtime", b"scram-sha-256").decode()
    db.execute(sql.SQL(
        "CREATE ROLE hub_ai_runtime LOGIN NOINHERIT NOSUPERUSER NOCREATEDB "
        "NOCREATEROLE NOREPLICATION NOBYPASSRLS CONNECTION LIMIT 8 PASSWORD {}"
    ).format(sql.Literal(verifier)))
    op.execute("GRANT hub_ai_reader TO hub_ai_runtime WITH INHERIT FALSE")
    op.execute("ALTER ROLE hub_ai_runtime SET default_transaction_read_only = on")
    op.execute("ALTER ROLE hub_ai_runtime SET statement_timeout = '3s'")
    op.execute("ALTER ROLE hub_ai_runtime SET idle_in_transaction_session_timeout = '10s'")


def downgrade() -> None:
    op.execute("DROP ROLE hub_ai_runtime")
