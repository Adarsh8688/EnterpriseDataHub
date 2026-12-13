"""Delay SVG links until Angular resolves them and replace the unbuilt favicon URL."""
from pathlib import Path
import sys


def prepare(index: Path) -> None:
    html = index.read_text(encoding="utf-8")
    updated = html.replace(
        '<use xlink:href="{{ getIcon(item.type,',
        '<use ng-attr-xlink:href="{{ getIcon(item.type,',
    ).replace("${require('./assets/favicons/favicon.ico')}", "data:,")
    if updated != html:
        index.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
