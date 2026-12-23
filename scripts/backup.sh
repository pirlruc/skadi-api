#!/bin/sh
# Back up the stores of the Compose stack into one directory: a logical dump of the database, a copy
# of its named volume, and the file with the secrets (INFRA-DR-005). It never prints a secret.
#   sh scripts/backup.sh <directory>            COMPOSE="docker compose -p skadi" to name a stack
# The copy leaves this host by the consumer's own means (INFRA-DR-002). The restore is restore.sh.
# stores: database volume:skadi_pg secrets:.env
set -eu

DIR="${1:?usage: backup.sh <directory>}"
COMPOSE="${COMPOSE:-docker compose}"
ENV_FILE="${ENV_FILE:-.env}"

umask 077
mkdir -p "$DIR"

echo "==> database: logical dump"
# The credentials come from the environment of the container, not from an argument (INFRA-DR-009).
$COMPOSE exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' >"$DIR/skadi.dump"
test -s "$DIR/skadi.dump"

echo "==> volume: skadi_pg"
container="$($COMPOSE ps -q postgres)"
volume="$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql"}}{{.Name}}{{end}}{{end}}' "$container")"
image="$(docker inspect -f '{{.Image}}' "$container")"
docker run --rm --entrypoint tar -v "$volume:/data:ro" "$image" czf - -C /data . >"$DIR/skadi_pg.tgz"
test -s "$DIR/skadi_pg.tgz"

echo "==> secrets: $ENV_FILE"
if [ -f "$ENV_FILE" ]; then
	cp "$ENV_FILE" "$DIR/env"
else
	echo "no $ENV_FILE: keep SESSION_SECRET and AUDIT_SECRET by other means" >&2
fi

echo "backup written to $DIR"
