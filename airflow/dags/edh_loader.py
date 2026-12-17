"""Classify transient loader errors without logging payloads or credentials."""
import runpy
import sys
from urllib.error import HTTPError, URLError

LOADERS = {"enterprise_datahub." + name for name in ("sales_csv", "inventory", "crm")}


def transient(error: Exception) -> bool:
    if isinstance(error, HTTPError):
        return error.code in {408, 429, 500, 502, 503, 504}
    if isinstance(error, URLError):
        error = error.reason
    if isinstance(error, (TimeoutError, ConnectionError)):
        return True
    cause = getattr(error, "orig", error)
    code = getattr(cause, "sqlstate", None)
    return code in {"08000", "08001", "08003", "08006", "40001", "40P01",
                    "55P03", "57P01", "57P02", "57P03", "53300"}


def main() -> int:
    module = sys.argv.pop(1)
    if module not in LOADERS:
        return 2
    try:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
    except Exception as error:
        return 75 if transient(error) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
