"""Generate independent development secrets once, without printing them."""
from base64 import urlsafe_b64encode
from pathlib import Path
from secrets import token_bytes, token_hex


def configure(path: Path) -> None:
    keys = ("AF_DB_PASSWORD", "AF_JWT_SECRET", "AF_API_SECRET", "AF_UI_PASSWORD")
    if path.exists():
        names = {line.partition("=")[0] for line in path.read_text().splitlines()
                 if line.partition("=")[2].strip()}
        if set((*keys, "AF_FERNET_KEY")) - names:
            raise ValueError("Incomplete Airflow configuration. Restore the original secrets.")
        return
    with path.open("x", encoding="ascii", newline="\n") as config:
        path.chmod(0o600)
        for key in keys:
            config.write(f"{key}={token_hex(32)}\n")
        config.write("AF_FERNET_KEY=" + urlsafe_b64encode(token_bytes(32)).decode() + "\n")


if __name__ == "__main__":
    configure(Path(__file__).resolve().parents[1] / ".env.airflow")
    print("Local Airflow configuration ready.")
