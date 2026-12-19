#!/bin/sh
# Fail when the project gates are below the pinned guardrails profile.
set -eu

cd "$(git rev-parse --show-toplevel)"
PROFILE=docs/guardrails/python/profile.thresholds.yml
PROJECT=api/pyproject.toml

expect() {
	if ! grep -F -q -- "$1" "$PROJECT"; then
		echo "pinned gates drifted: $PROJECT lacks $1" >&2
		exit 1
	fi
}

branches="$(python3 scripts/read-threshold.py "$PROFILE" branch_coverage)"
docs="$(python3 scripts/read-threshold.py "$PROFILE" doc_coverage)"
complexity="$(python3 scripts/read-threshold.py "$PROFILE" max_cyclomatic_complexity)"
expect "--cov-fail-under=$branches"
expect "fail-under = $docs"
expect "max-complexity = $complexity"
echo "coverage $branches, docs $docs, complexity $complexity"
