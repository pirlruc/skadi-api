#!/bin/sh
# Local parity for the API, its image, and the Compose stack (CI-008).
# ci-jobs: python-quality openapi api-lint api-build api-scan api-publish compose-smoke docs ignore-horizon workflow-policy pins scaffold-verify threshold-drift suppressions dependency-review codeql scorecard release required
set -eu

ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

IMAGE=skadi-api:local
REPORTS="$ROOT/.cache/reports"
IMAGE_MB="$(python3 scripts/read-threshold.py docs/guardrails/docker/profile.thresholds.yml image_max_size_mb)"
MAX_BYTES=$((IMAGE_MB * 1024 * 1024))
CC_MAX="$(python3 scripts/read-threshold.py docs/guardrails/python/profile.thresholds.yml max_cyclomatic_complexity)"
COMPOSE="docker compose -p skadi-gate --env-file .env.example -f docker-compose.yml -f docker-compose.smoke.yml"
export CC_MAX

cleanup() {
	$COMPOSE down -v --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "==> test postgres"
docker compose -f api/docker-compose.test.yml up --wait

echo "==> pins, thresholds, docs, callers"
sh scripts/check-pins.sh
sh scripts/check-threshold-drift.sh
sh scripts/check-workflow-callers.sh
for file in README.md CHANGELOG.md docs/ai-agent-handoff.md docs/issues.yml; do
	test -s "$file"
done
python3 scripts/lint-doc-links.py

echo "==> suppressions"
python3 scripts/check_suppressions.py --base origin/main

echo "==> secrets"
# The same version, folder, and range as in CI: from api/, over the history of every branch.
GIT_COMMON="$(git rev-parse --path-format=absolute --git-common-dir)"
docker run --rm -u "$(id -u):$(id -g)" -v "$ROOT:$ROOT:ro" -v "$GIT_COMMON:$GIT_COMMON:ro" -w "$ROOT/api" \
	ghcr.io/gitleaks/gitleaks@sha256:b109bc5f8f76a38196a3e413704fc5b9e3c32360bce4e4b603bd6f45b3721dbb \
	detect --source . --no-banner --redact

echo "==> scaffold"
sh scripts/check-scaffold-local.sh

echo "==> ignore horizon and workflow policy"
# The scaffold step cloned the pinned commondevops. Its scripts are the ones CI runs.
TOOL="$ROOT/.cache/commondevops/scripts"
# CI does not have the cache in the repository, and commondevops has ignore files of its own.
stage="$(mktemp -d)"
mv .cache "$stage/cache"
horizon=0
python3 "$stage/cache/commondevops/scripts/check_ignore_horizon.py" "$ROOT" || horizon=$?
mv "$stage/cache" .cache
rmdir "$stage"
test "$horizon" -eq 0
python3 "$TOOL/check_concurrency_groups.py" .github/workflows
.cache/scaffold-venv/bin/python "$TOOL/check_workflow_permissions.py" .github/workflows

echo "==> openapi breaking changes"
# The hosted workflow runs the copies in this repository. They must be the pinned ones.
cmp "$TOOL/openapi-diff.sh" scripts/openapi-diff.sh
cmp "$TOOL/fetch-verified.sh" scripts/fetch-verified.sh
base="$(git merge-base origin/main HEAD)"
if git cat-file -e "$base:api/openapi.json" 2>/dev/null; then
	mkdir -p .cache
	git show "$base:api/openapi.json" > .cache/openapi-base.json
	bash scripts/openapi-diff.sh "$ROOT/.cache/openapi-base.json" "$ROOT/api/openapi.json"
else
	echo "no document on the base commit"
fi

echo "==> api gates"
mkdir -p "$REPORTS"
(
	cd api
	uv sync --frozen
	uv run ruff check .
	uv run ruff format --check .
	# Same tree CI typechecks. pydevops 3.11.4 High mypy_any_per_kloc_lt is 1.0.
	uv run mypy . --exclude '(\.devops|\.venv|docs/guardrails)' --any-exprs-report "$REPORTS/mypy"
	uv run pylint ./src ./alembic ./scripts
	# CI replaces the configured ignore-paths, so its issue density also counts tests.
	uv run pylint . --ignore=.venv,.devops,docs --ignore-paths='\.devops' \
		--output-format=json --exit-zero > "$REPORTS/pylint.json"
	uv run interrogate src
	uv run pydoclint .
	uv run bandit -q -c pyproject.toml -r src
	uv run radon cc . -s -j -e '.venv/*,.devops/*,docs/*' > "$REPORTS/cc.json"
	uv run radon mi . -s -j -e '.venv/*,.devops/*,docs/*' > "$REPORTS/mi.json"
	python3 ../scripts/check-quality-density.py "$REPORTS"
	uv run python scripts/export_openapi.py --check
	uv run pytest -q
)

echo "==> image"
docker build -q -t "$IMAGE" api
size="$(docker image inspect "$IMAGE" --format '{{.Size}}')"
echo "$IMAGE $size bytes (limit $MAX_BYTES)"
test "$size" -le "$MAX_BYTES"

echo "==> compose"
cleanup
$COMPOSE up --wait --build --quiet-pull
curl -fsS "http://127.0.0.1:${API_PORT:-8010}/api/v1/health"
curl -fsS "http://127.0.0.1:${WEB_PORT:-5183}/api/v1/health" # through the web app
curl -fsS -o /dev/null "http://127.0.0.1:${WEB_PORT:-5183}/"

echo "==> a new account gets its mail from the worker"
curl -fsS -o /dev/null "http://127.0.0.1:${API_PORT:-8010}/api/v1/auth/register" -H 'Content-Type: application/json' \
	-d '{"email": "gate@example.org", "password": "three plain words here", "alias": "Gate"}'
tries=0
until curl -fsS "http://127.0.0.1:${MAILPIT_PORT:-8025}/api/v1/messages" | grep -q 'gate@example.org'; do
	tries=$((tries + 1))
	test "$tries" -le 20
	sleep 1
done

echo "==> database dump and restore"
$COMPOSE exec -T postgres sh -c '
	pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc > /tmp/backup &&
	createdb -U "$POSTGRES_USER" restored &&
	pg_restore -U "$POSTGRES_USER" -d restored --no-owner --exit-on-error /tmp/backup'

echo "==> check-ci-local passed"
