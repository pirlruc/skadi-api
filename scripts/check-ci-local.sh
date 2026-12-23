#!/bin/sh
# Local parity for the API, its image, and the Compose stack (CI-008). It uses the same paths,
# excludes, and pinned scripts as CI. A job that cannot run here prints `skipped: <job> (reason)`,
# and the run fails when a job below is neither run nor named.
# ci-jobs: python-quality openapi-diff image-guard api-lint api-build api-scan api-publish compose-smoke tenant-outsider required docs policy migration pins scaffold-verify threshold-drift suppressions dependency-review codeql scorecard version-preflight version supply-chain images release release-digests mutation gate
set -eu

ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

IMAGE=skadi-api:local
REPORTS="$ROOT/.cache/reports"
TOOL="$ROOT/.cache/commondevops/scripts"
CONTAINER="$ROOT/.cache/containerdevops"
PYDEVOPS="$ROOT/.cache/pydevops"
PYDEVOPS_PIN=499468c52870020bba598a0d1a389c2bc720f45e  # pydevops 4.0.3, as ci.yml pins it
CONTAINER_PIN=3c61eb4aecb95e65638d79f125a109e4bfba20b9 # containerdevops 6.26.0, as images.yml pins it
IMAGE_MB="$(python3 scripts/read-threshold.py docs/guardrails/docker/profile.thresholds.yml image_max_size_mb)"
MAX_BYTES=$((IMAGE_MB * 1024 * 1024))
CC_MAX="$(python3 scripts/read-threshold.py docs/guardrails/python/profile.thresholds.yml max_cyclomatic_complexity)"
COV_LINES="$(python3 scripts/read-threshold.py docs/guardrails/python/profile.thresholds.yml statement_coverage)"
COV_BRANCHES="$(python3 scripts/read-threshold.py docs/guardrails/python/profile.thresholds.yml branch_coverage)"
COMPOSE="docker compose -p skadi-gate --env-file .env.example -f docker-compose.yml -f docker-compose.smoke.yml"
export CC_MAX COV_LINES COV_BRANCHES

RAN=""
SKIPPED=""
ran() {
	RAN="${RAN} $*"
}
skipped() {
	echo "skipped: $1 ($2)"
	SKIPPED="${SKIPPED} $1"
}

cleanup() {
	$COMPOSE down -v --remove-orphans >/dev/null 2>&1 || true
	docker compose -p skadi-tenant --env-file .env.example -f docker-compose.yml -f docker-compose.smoke.yml down -v --remove-orphans >/dev/null 2>&1 || true
}
trap cleanup EXIT

# The jobs of images.yml, release.yml, and ops.yml come from the workflow files, so a value is
# never written twice.
workflow_value() {
	.cache/scaffold-venv/bin/python - "$@" <<'PY'
import sys

import yaml

path, job, key = sys.argv[1:4]
print(yaml.safe_load(open(path, encoding="utf-8"))["jobs"][job]["with"][key].strip())
PY
}

echo "==> base branch"
# Every comparison with the base needs the base as GitHub has it.
git fetch --quiet origin main

echo "==> test postgres"
docker compose -f api/docker-compose.test.yml up --wait

echo "==> pins, thresholds, docs, callers"
sh scripts/check-pins.sh
sh scripts/check-threshold-drift.sh
sh scripts/check-workflow-callers.sh
for file in README.md CHANGELOG.md docs/ai-agent-handoff.md docs/issues.yml SECURITY.md; do
	test -s "$file"
done
python3 scripts/lint-doc-links.py

echo "==> secrets"
# The same version and range as CI: the repository root, its .gitleaks.toml, and the history of every branch.
GIT_COMMON="$(git rev-parse --path-format=absolute --git-common-dir)"
docker run --rm -u "$(id -u):$(id -g)" -v "$ROOT:$ROOT:ro" -v "$GIT_COMMON:$GIT_COMMON:ro" -w "$ROOT" \
	ghcr.io/gitleaks/gitleaks@sha256:b109bc5f8f76a38196a3e413704fc5b9e3c32360bce4e4b603bd6f45b3721dbb \
	detect --source . --config .gitleaks.toml --no-banner --redact

echo "==> scaffold, the pinned commondevops, and its virtual environment"
sh scripts/check-scaffold-local.sh

echo "==> containerdevops at the pin of images.yml"
if [ "$(git -C "$CONTAINER" rev-parse HEAD 2>/dev/null || true)" != "$CONTAINER_PIN" ]; then
	rm -rf "$CONTAINER"
	mkdir -p "$CONTAINER"
	git -C "$CONTAINER" init -q
	git -C "$CONTAINER" fetch -q --depth 1 https://github.com/pirlruc/containerdevops.git "$CONTAINER_PIN"
	git -C "$CONTAINER" checkout -q --detach FETCH_HEAD
fi
grep -q "container-lint.yml@${CONTAINER_PIN}" .github/workflows/images.yml

echo "==> pydevops at the pin of ci.yml"
if [ "$(git -C "$PYDEVOPS" rev-parse HEAD 2>/dev/null || true)" != "$PYDEVOPS_PIN" ]; then
	rm -rf "$PYDEVOPS"
	mkdir -p "$PYDEVOPS"
	git -C "$PYDEVOPS" init -q
	git -C "$PYDEVOPS" fetch -q --depth 1 https://github.com/pirlruc/pydevops.git "$PYDEVOPS_PIN"
	git -C "$PYDEVOPS" checkout -q --detach FETCH_HEAD
fi
grep -q "python-quality.yml@${PYDEVOPS_PIN}" .github/workflows/ci.yml

echo "==> suppressions"
python3 scripts/check_suppressions.py --base origin/main
ran suppressions

echo "==> ops.yml and release.yml: the jobs of commondevops that run here"
# The pinned run-ops-local runs docs, policy, migration, tenant-outsider (the stack of
# scripts/tenant-start.sh, project skadi-tenant), pins, scaffold-verify, threshold-drift, and
# suppressions of ops.yml, and the version check of release.yml. It names the others.
sh scripts/run-ops-local.sh .github/workflows/ops.yml
ran docs policy migration tenant-outsider pins scaffold-verify threshold-drift
# The job leaves its stack up. The compose step below needs the same ports.
cleanup
sh scripts/run-ops-local.sh .github/workflows/release.yml
ran version-preflight
skipped version "a one-line output of the tag, which only a tag push has"
skipped supply-chain "needs the SBOM and code scanning upload of a tag run"
skipped release "needs contents: write on a tag"
skipped release-digests "needs the published image and contents: write"
skipped images "the same jobs run below as api-lint, api-build, api-scan, and compose-smoke"
skipped required "an aggregate of GitHub job results"

echo "==> openapi breaking changes"
# openapi.yml runs the pinned script, and so does this.
base="$(git merge-base origin/main HEAD)"
if git cat-file -e "$base:api/openapi.json" 2>/dev/null; then
	mkdir -p .cache
	git show "$base:api/openapi.json" >.cache/openapi-base.json
	bash "$TOOL/openapi-diff.sh" "$ROOT/.cache/openapi-base.json" "$ROOT/api/openapi.json"
else
	echo "no document on the base commit"
fi
ran openapi-diff

echo "==> api gates"
mkdir -p "$REPORTS"
(
	cd api
	uv sync --frozen
	uv run ruff check .
	uv run ruff format --check .
	# Same tree CI typechecks. pydevops 4.0.3 High mypy_any_per_kloc_lt is 1.0, with strict mypy.
	uv run mypy . --exclude '(\.devops|\.venv|docs/guardrails)' --any-exprs-report "$REPORTS/mypy"
	uv run pylint ./src ./alembic ./scripts
	# CI replaces the configured ignore-paths, so its issue density also counts tests. As
	# ci_run_quality.sh does, tests and src go on PYTHONPATH, so a helper named like a stdlib module
	# shows up here and not only in CI.
	PYTHONPATH=tests:src uv run pylint . --ignore=.venv,.devops,docs --ignore-paths='\.devops' \
		--output-format=json --exit-zero >"$REPORTS/pylint.json"
	uv run interrogate src
	uv run pydoclint .
	uv run bandit -q -c pyproject.toml -r src
	uv run radon cc . -s -j -e '.venv/*,.devops/*,docs/*' >"$REPORTS/cc.json"
	uv run radon mi . -s -j -e '.venv/*,.devops/*,docs/*' >"$REPORTS/mi.json"
	python3 ../scripts/check-quality-density.py "$REPORTS"
	# vulture_deptry_gate (PY-QUAL-003): the command and the exclude of pydevops 4.0.3.
	uv run vulture . --exclude ".devops,.venv,.github,build,dist"
	uv run deptry .
	# hypothesis_profile: ci (PY-TEST-004) has to be registered with derandomize=True.
	PYTHONPATH=. uv run python "$PYDEVOPS/scripts/hypothesis_profile_check.py" ci tests
	uv run python scripts/export_openapi.py --check
	# Measured as pydevops does (cov_source=src), with the line and the branch floor apart.
	uv run pytest -q --hypothesis-profile ci --cov-report="json:$REPORTS/coverage.json"
	python3 - "$REPORTS/coverage.json" <<'PY'
import json
import os
import sys

totals = json.load(open(sys.argv[1], encoding="utf-8"))["totals"]
found = {
    "lines": (totals["percent_statements_covered"], float(os.environ["COV_LINES"])),
    "branches": (totals["percent_branches_covered"], float(os.environ["COV_BRANCHES"])),
}
for name, (value, floor) in found.items():
    print(f"coverage ({name}): {value:.2f}% (required: >= {floor})")
if any(value < floor for value, floor in found.values()):
    sys.exit("coverage is below a floor")
PY
	# PY-API-004: the models and the migrations agree. The tests leave the test database at head.
	DATABASE_URL=postgresql+psycopg://skadi:skadi@127.0.0.1:54331/skadi uv run alembic check
)
ran python-quality
echo "note: python-quality runs the tools of api/uv.lock here and the ci-python image in CI, so a tool release can differ"

echo "==> image: hadolint, base age, size, dive, trivy, syft, and grype as the build and scan jobs run them"
bash "$CONTAINER/scripts/check-container-local.sh" --dockerfile "$ROOT/api/Dockerfile" --context "$ROOT/api" --size-class application --image "$(docker build -q -t "$IMAGE" api)"
size="$(docker image inspect "$IMAGE" --format '{{.Size}}')"
echo "$IMAGE $size bytes (limit $MAX_BYTES)"
test "$size" -le "$MAX_BYTES"
# dockle with no exemption, as api-build runs it.
sh "$CONTAINER/scripts/dockle-image.sh" "$IMAGE"
ran api-lint api-build api-scan

echo "==> compose"
cleanup
$COMPOSE up --wait --build --quiet-pull
curl -fsS "http://127.0.0.1:${API_PORT:-8010}/api/v1/health"
# The web app is behind a profile of the smoke file. Its own end-to-end job runs it against this API.

echo "==> header checks of compose-smoke"
# The http_checks of images.yml: URL | status | Header: text | ...
workflow_value .github/workflows/images.yml compose-smoke http_checks | while IFS= read -r line; do
	url="$(printf '%s' "$line" | awk -F' [|] ' '{print $1}' | sed "s/127.0.0.1:8010/127.0.0.1:${API_PORT:-8010}/")"
	status="$(printf '%s' "$line" | awk -F' [|] ' '{print $2}')"
	headers="$(curl -sS -o /dev/null -D - "$url")"
	test "$(printf '%s' "$headers" | head -n 1 | awk '{print $2}')" = "$status"
	printf '%s' "$line" | awk -F' [|] ' '{for (i = 3; i <= NF; i++) print $i}' | while IFS= read -r wanted; do
		printf '%s\n' "$headers" | tr -d '\r' | grep -i -F -q -- "$wanted"
	done
	echo "ok: $url"
done
ran compose-smoke

echo "==> a new account gets its mail from the worker"
curl -fsS -o /dev/null "http://127.0.0.1:${API_PORT:-8010}/api/v1/auth/register" -H 'Content-Type: application/json' \
	-d '{"email": "gate@example.org", "password": "three plain words here", "alias": "Gate"}'
tries=0
until curl -fsS "http://127.0.0.1:${MAILPIT_PORT:-8025}/api/v1/messages" | grep -q 'gate@example.org'; do
	tries=$((tries + 1))
	test "$tries" -le 20
	sleep 1
done

echo "==> backup and restore of every store (INFRA-DR-005, INFRA-DR-008)"
sh scripts/check-backup-restore.sh
BACKUPS="$(mktemp -d)"
export COMPOSE ENV_FILE=.env.example
sh scripts/backup.sh "$BACKUPS"
RESTORE_DB=restored sh scripts/restore.sh "$BACKUPS"
# The restored scratch database has the rows of the running one.
count() {
	$COMPOSE exec -T postgres sh -c "psql -U \"\$POSTGRES_USER\" -d $1 -Atc 'select count(*) from users'"
}
test "$(count restored)" = "$(count skadi)"
test "$(count restored)" -ge 1
rm -rf "$BACKUPS"

echo "==> jobs that only GitHub or a schedule can run"
skipped image-guard "runs only on a Dependabot pull request"
skipped api-publish "pushes and signs the image, which needs the registry and a tag"
skipped dependency-review "needs the pull request diff from the GitHub API"
skipped codeql "needs the code scanning upload"
skipped scorecard "needs the GitHub API and runs on the default branch"
skipped mutation "weekly, about 5,500 mutants. The gate script and its tests run in pytest above. Run one package by hand: cd api && uv run mutmut run 'skadi.tokens.*'"
skipped gate "adds the counts of the mutation jobs, which did not run"

echo "==> every job of the workflows is run or named above"
.cache/scaffold-venv/bin/python - "$RAN" "$SKIPPED" <<'PY'
import pathlib
import sys

import yaml

handled = set(sys.argv[1].split()) | set(sys.argv[2].split())
text = pathlib.Path("scripts/check-ci-local.sh").read_text(encoding="utf-8")
listed = set(next(line for line in text.splitlines() if line.startswith("# ci-jobs: ")).split()[2:])
found = {
    job
    for path in pathlib.Path(".github/workflows").glob("*.yml")
    for job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]
}
problems = sorted(found - listed) + sorted(listed - found) + sorted(listed - handled)
if problems:
    sys.exit("jobs that are not in the marker, or not run or named: " + " ".join(problems))
print(f"{len(found)} jobs: {len(set(sys.argv[1].split()))} run, {len(set(sys.argv[2].split()))} named as skipped")
PY

echo "==> check-ci-local passed"
