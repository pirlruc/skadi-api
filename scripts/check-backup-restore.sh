#!/bin/sh
# INFRA-DR-008: backup.sh and restore.sh name the same stores, and every named volume of the Compose
# file is among them. A store that one script lacks fails the check.
set -eu

ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

stores() {
	grep '^# stores:' "$1" | sed 's/^# stores://' | tr ' ' '\n' | grep . | sort
}

backup="$(stores scripts/backup.sh)"
restore="$(stores scripts/restore.sh)"
if [ "$backup" != "$restore" ]; then
	echo "backup.sh and restore.sh name different stores:" >&2
	echo "backup: $backup" >&2
	echo "restore: $restore" >&2
	exit 1
fi

volumes="$(docker compose --env-file .env.example -f docker-compose.yml config --volumes | sort)"
for name in $volumes; do
	echo "$backup" | grep -qx "volume:$name" || {
		echo "the volume $name of docker-compose.yml is not in the backup" >&2
		exit 1
	}
done
echo "$backup" | grep -qx database || {
	echo "the backup does not name the database" >&2
	exit 1
}
echo "backup and restore name the same stores: $(echo "$backup" | tr '\n' ' ')"
