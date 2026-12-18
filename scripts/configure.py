"""Generate local development credentials once. Run from the repository root."""
from pathlib import Path
from secrets import token_hex


def main() -> None:
    target = Path(__file__).resolve().parents[1] / ".env"
    existing = target.read_text(encoding="utf-8") if target.exists() else ""
    names = {line.partition("=")[0].strip() for line in existing.splitlines()
             if line.partition("=")[2].strip()}
    required = ("WAREHOUSE_PASSWORD", "STATUS_PASSWORD", "INGEST_PASSWORD", "DBT_PASSWORD", "POWERBI_PASSWORD", "AI_PASSWORD")
    missing = [key for key in required if key not in names]
    if missing:
        with target.open("a", encoding="utf-8", newline="\n") as config:
            if existing and not existing.endswith("\n"):
                config.write("\n")
            for name in missing:
                config.write(f"{name}={token_hex(32)}\n")
    print("Local configuration ready.")


if __name__ == "__main__":
    main()
