#!/bin/sh
set -eu
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
docker compose up -d --build --wait
printf '%s\n' 'API: http://localhost:8000/docs' 'Mailpit: http://localhost:8025'
