#!/bin/sh
set -eu
cd "$(dirname "$0")"
[ "$#" -eq 1 ] && [ -f "$1" ] && [ -s "$1" ] || { echo "Usage: ./restore.sh backups/file.dump"; exit 2; }
printf '%s' 'Replace the local database contents with this backup? Type RESTORE: '
read -r answer
[ "$answer" = RESTORE ] || { echo "Cancelled"; exit 1; }
docker compose stop api
trap 'docker compose start api' EXIT
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --single-transaction --exit-on-error' < "$1"
echo "Restore completed"
