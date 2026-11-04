#!/usr/bin/env bash
# STK launch kit — VPS-A production stack (no compose mysql)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
cd "$ROOT"
if [[ ! -f .env ]]; then
  echo "Missing $ROOT/.env — copy .env.example and set Timeweb MYSQL_*" >&2
  exit 1
fi
docker compose --env-file .env \
  -f infra/platform/docker-compose.yml \
  -f infra/platform/docker-compose.broadcast.yml \
  up -d --build
echo "Check: curl -sS https://YOUR_DOMAIN/health"
