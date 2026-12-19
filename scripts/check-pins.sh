#!/bin/sh
# SC-DEP-004: gitlinks equal the peeled tags in docs/pins.yml.
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "${ROOT}"

python3 - <<'PY'
import subprocess
import sys
from pathlib import Path

pins: dict[str, dict[str, str]] = {}
current: dict[str, str] | None = None
for raw in Path("docs/pins.yml").read_text(encoding="utf-8").splitlines():
    line = raw.split("#", 1)[0].rstrip()
    if not line.strip():
        continue
    if not line.startswith(" ") and line.endswith(":"):
        current = {}
        pins[line[:-1]] = current
        continue
    if current is None or ":" not in line:
        raise SystemExit(f"bad pins line: {raw}")
    key, value = (part.strip() for part in line.split(":", 1))
    current[key] = value.strip().strip('"')

for name, pin in pins.items():
    path, tag, sha = pin["path"], pin["tag"], pin["sha"]
    got = subprocess.check_output(["git", "rev-parse", f"HEAD:{path}"], text=True).strip()
    if got != sha:
        print(f"SC-DEP-004: {path} gitlink {got} != {tag} {sha}", file=sys.stderr)
        raise SystemExit(1)
    print(f"SC-DEP-004: {name} {path} @ {tag} ({sha})")
PY
