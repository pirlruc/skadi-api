#!/bin/sh
# GS-LOCAL-001: scaffold checks from the commondevops pin, not a second copy.
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "${ROOT}"
PIN=080d079a8e18be2ee4fb617e5204cc9a5368a6e1 # v6.31.0, the commit that ops.yml pins
dest="${ROOT}/.cache/commondevops"

if ! git -C "${dest}" rev-parse --verify HEAD >/dev/null 2>&1 || [ "$(git -C "${dest}" rev-parse HEAD)" != "${PIN}" ]; then
	rm -rf "${dest}"
	mkdir -p "${ROOT}/.cache"
	git clone --filter=blob:none --no-checkout https://github.com/pirlruc/commondevops.git "${dest}"
	git -C "${dest}" fetch --depth 1 origin "${PIN}"
	git -C "${dest}" checkout --detach FETCH_HEAD
fi

held="${ROOT}/.cache"
stage="$(mktemp -d)"
mv "${held}" "${stage}/cache"
python3 "${stage}/cache/commondevops/scripts/check-guardrails-packs.py" --root "${ROOT}"
mv "${stage}/cache" "${held}"
rmdir "${stage}"

venv="${ROOT}/.cache/scaffold-venv"
if [ ! -x "${venv}/bin/python" ]; then
	py=python3
	if command -v python3.13 >/dev/null 2>&1; then
		py=python3.13
	fi
	"${py}" -m venv "${venv}"
	"${venv}/bin/pip" install -q --require-hashes -r "${dest}/scripts/scaffold-requirements.txt"
fi
"${venv}/bin/python" "${dest}/scripts/issues-sync.py" --yaml docs/issues.yml --validate-only
