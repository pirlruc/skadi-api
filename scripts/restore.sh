#!/bin/sh
# Restore the stores of a backup made by backup.sh. It waits until the database is ready, then
# restores the dump into the database RESTORE_DB (default: the database of the stack). Restoring
# over a database that has tables needs RESTORE_REPLACE=1.
#   sh scripts/restore.sh <directory>
#   RESTORE_DB=scratch sh scripts/restore.sh <directory>       a check that touches nothing else
#   RESTORE_VOLUME=skadi_pg sh scripts/restore.sh <directory>  into an empty volume, stack stopped
# stores: database volume:skadi_pg secrets:.env
set -eu

DIR="${1:?usage: restore.sh <directory>}"
COMPOSE="${COMPOSE:-docker compose}"
ENV_FILE="${ENV_FILE:-.env}"
RESTORE_DB="${RESTORE_DB:-}"

echo "==> database: wait until it is ready"
tries=0
until $COMPOSE exec -T postgres sh -c 'pg_isready -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"'; do
	tries=$((tries + 1))
	test "$tries" -le 60
	sleep 1
done

echo "==> database: restore the dump"
export RESTORE_DB RESTORE_REPLACE="${RESTORE_REPLACE:-}"
$COMPOSE exec -T -e RESTORE_DB -e RESTORE_REPLACE postgres sh -c '
	set -eu
	target="${RESTORE_DB:-$POSTGRES_DB}"
	if [ "$target" != "$POSTGRES_DB" ]; then
		dropdb -U "$POSTGRES_USER" --if-exists "$target"
		createdb -U "$POSTGRES_USER" "$target"
	elif [ -n "$(psql -U "$POSTGRES_USER" -d "$target" -Atc "select 1 from pg_tables where schemaname = '"'"'public'"'"' limit 1")" ]; then
		test -n "$RESTORE_REPLACE" || { echo "the database has tables: set RESTORE_REPLACE=1" >&2; exit 1; }
		pg_restore -U "$POSTGRES_USER" -d "$target" --clean --if-exists --no-owner --exit-on-error
		exit 0
	fi
	pg_restore -U "$POSTGRES_USER" -d "$target" --no-owner --exit-on-error
' <"$DIR/skadi.dump"

if [ -n "${RESTORE_VOLUME:-}" ]; then
	echo "==> volume: $RESTORE_VOLUME"
	if [ -n "$(docker ps -q --filter "volume=$RESTORE_VOLUME")" ]; then
		echo "stop the stack that uses $RESTORE_VOLUME first" >&2
		exit 1
	fi
	docker run --rm -i --entrypoint sh -v "$RESTORE_VOLUME:/data" \
		"${RESTORE_IMAGE:?set RESTORE_IMAGE to the postgres image of the stack}" \
		-c 'test -z "$(ls -A /data)" && tar xzf - -C /data' <"$DIR/skadi_pg.tgz"
fi

echo "==> secrets: $ENV_FILE"
if [ -f "$DIR/env" ] && [ ! -e "$ENV_FILE" ]; then
	(umask 077 && cp "$DIR/env" "$ENV_FILE")
elif [ -f "$DIR/env" ]; then
	echo "$ENV_FILE exists and stays as it is; the saved copy is $DIR/env"
fi

echo "restore finished"
