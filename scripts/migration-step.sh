#!/bin/bash
# One step of the migration round trip (APP-SQL-001), for common-migration and for the local gate.
# The workflow runs it in the tree whose migrations apply, from the script of the current tree:
#   bash "${CURRENT_TREE}/scripts/migration-step.sh" upgrade|downgrade|seed|counts|revision|setup
# CURRENT_TREE is the current tree. TARGET_REVISION is the revision for the downgrade.
# DATABASE_URL names a database that setup drops and creates on the test Postgres of Compose.
set -euo pipefail

: "${CURRENT_TREE:?CURRENT_TREE names the current tree}"
UV="${CURRENT_TREE}/.uv-venv/bin/uv"
ROWS="${CURRENT_TREE}/api/scripts/migration_rows.py"
export DATABASE_URL="${DATABASE_URL:-postgresql+psycopg://skadi:skadi@127.0.0.1:54331/skadi_migration}"

# Runs in the current tree, so a tree from an old release needs none of the helper files.
rows() {
	"${UV}" run --frozen --no-dev --project "${CURRENT_TREE}/api" python "${ROWS}" "$1"
}

case "${1:-}" in
setup)
	docker compose -f "${CURRENT_TREE}/api/docker-compose.test.yml" up --wait -d
	# UV_BOOTSTRAP is a uv of the host that makes the virtual environment where python3-venv is
	# missing. The uv that runs the migrations is the one with the hashes in either case.
	if [[ -n "${UV_BOOTSTRAP:-}" ]]; then
		"${UV_BOOTSTRAP}" venv -q --clear "${CURRENT_TREE}/.uv-venv"
		"${UV_BOOTSTRAP}" pip install -q --python "${CURRENT_TREE}/.uv-venv" --require-hashes -r "${CURRENT_TREE}/scripts/uv-requirements.txt"
	else
		python3 -m venv "${CURRENT_TREE}/.uv-venv"
		"${CURRENT_TREE}/.uv-venv/bin/pip" install -q --require-hashes -r "${CURRENT_TREE}/scripts/uv-requirements.txt"
	fi
	"${UV}" sync --frozen --no-dev --project "${CURRENT_TREE}/api"
	rows reset
	;;
upgrade)
	(cd api && "${UV}" run --frozen --no-dev alembic upgrade head)
	;;
downgrade)
	(cd api && "${UV}" run --frozen --no-dev alembic downgrade "${TARGET_REVISION:-base}")
	;;
seed | counts | revision)
	rows "$1"
	;;
*)
	echo "usage: migration-step.sh setup|upgrade|downgrade|seed|counts|revision" >&2
	exit 2
	;;
esac
