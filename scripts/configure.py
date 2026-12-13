"""Generate local development credentials once. Run from the repository root."""
from pathlib import Path
from secrets import token_hex


def main() -> None:
    target = Path(__file__).resolve().parents[1] / ".env"
    try:
        with target.open("x", encoding="utf-8", newline="\n") as config:
            for name in ("WAREHOUSE_PASSWORD", "STATUS_PASSWORD"):
                config.write(f"{name}={token_hex(32)}\n")
    except FileExistsError:
        print("Existing .env retained.")
    else:
        print("Created local .env.")


if __name__ == "__main__":
    main()
