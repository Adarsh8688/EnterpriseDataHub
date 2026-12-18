from pathlib import Path
import runpy
from unittest.mock import patch


def test_ai_permissions_are_limited_to_marts() -> None:
    migration = runpy.run_path(str(Path("database/migrations/versions/0012_ai_reader.py")))
    assert migration["down_revision"] == "0011"
    assert set(migration["MARTS"]) == {"monthly_sales", "daily_stock"}
    with patch("alembic.op.execute") as execute:
        migration["upgrade"]()
        statements = [call.args[0] for call in execute.call_args_list]
        assert "NOLOGIN" in statements[0]
        assert len(statements) == 4
        for mart in migration["MARTS"]:
            assert any(f"GRANT SELECT ON gold.{mart} TO hub_ai_reader" in sql for sql in statements)
        execute.reset_mock()
        migration["downgrade"]()
        assert execute.call_args.args[0] == "DROP ROLE hub_ai_reader"
