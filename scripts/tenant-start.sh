#!/bin/bash
# Starts the stack that the tenant-outsider job calls, waits until it is ready, and writes the
# seed file with two teams, an athlete, and the identifiers that hang from them (APP-TENANT-002).
# Stop it with: docker compose -p skadi-tenant down -v
set -euo pipefail

cd "$(dirname "$0")/.."
: "${API_PORT:=8010}" "${MAILPIT_PORT:=8025}"
export API_PORT MAILPIT_PORT
docker compose -p skadi-tenant --env-file .env.example -f docker-compose.yml -f docker-compose.smoke.yml \
	up -d --wait --build --quiet-pull postgres migrate api worker mailpit
python3 api/scripts/tenant_seed.py --api "http://127.0.0.1:${API_PORT}" --mail "http://127.0.0.1:${MAILPIT_PORT}" \
	--out .cache/tenant-seeds.json
