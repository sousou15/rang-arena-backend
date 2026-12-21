#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p backups
file=${1:-backups/rang-$(date -u +%Y%m%d-%H%M%S).dump}
[ ! -e "$file" ] || { echo "Backup path already exists"; exit 1; }
tmp="$file.partial"
trap 'rm -f "$tmp"' EXIT HUP INT TERM
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$tmp"
mv "$tmp" "$file"
echo "Backup: $file"
