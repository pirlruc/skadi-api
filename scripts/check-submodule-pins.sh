#!/bin/sh
# SC-DEP-004: gitlink SHAs equal docs/pins.yml. Token-free.
set -eu

ROOT="$(git rev-parse --show-toplevel)"
cd "${ROOT}"
sh scripts/check-pins.sh

if [ -f scripts/setup-library-submodules.sh ]; then
	GR_TAG="$(awk '/^guardrails:$/{f=1} f && /^  tag:/{gsub(/"/,""); print $2; exit}' docs/pins.yml)"
	default="$(grep -E '^GUARDRAILS_REF=' scripts/setup-library-submodules.sh | sed 's/.*:-\([^}]*\)}.*/\1/')"
	if [ "${default}" != "${GR_TAG}" ]; then
		echo "SC-DEP-004: GUARDRAILS_REF default ${default} != ${GR_TAG}" >&2
		exit 1
	fi
	echo "SC-DEP-004: GUARDRAILS_REF default ${default}"
fi
