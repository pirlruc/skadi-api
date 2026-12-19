"""Write `openapi.json`, or with `--check` fail when the committed file is old."""

import json
import sys
from pathlib import Path

from skadi.app import create_app
from skadi.settings import Settings

_TARGET = Path(__file__).resolve().parents[1] / "openapi.json"


def main() -> int:
    """Return the exit status."""
    document = json.dumps(create_app(Settings()).openapi(), indent=2, ensure_ascii=False) + "\n"
    if "--check" not in sys.argv:
        _TARGET.write_text(document, encoding="utf-8")
        return 0
    if _TARGET.read_text(encoding="utf-8") == document:
        return 0
    print("openapi.json is old. Run scripts/export_openapi.py.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
