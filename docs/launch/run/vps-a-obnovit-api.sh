#!/bin/sh
# Replace only the match service. Database, nginx and the picture stay up.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname "$0")/../../.." && pwd)
cd "$ROOT"
IMAGE=${STK_API_IMAGE:?}
COMPOSE="docker compose --env-file .env -f infra/platform/docker-compose.yml -f infra/platform/docker-compose.broadcast.yml"
OLD_ID=$($COMPOSE ps -q api || true)
OLD_IMAGE=""
if [ -n "$OLD_ID" ]; then
  OLD_IMAGE=$(docker inspect -f '{{.Image}}' "$OLD_ID")
fi
# 75 means the new image never replaced the running one, so the receiver tries again.
docker pull "$IMAGE" || exit 75
export STK_API_IMAGE="$IMAGE"

restore_old() {
  if [ -z "$OLD_IMAGE" ]; then
    return 0
  fi
  docker tag "$OLD_IMAGE" stk-platform-api:rollback
  export STK_API_IMAGE="stk-platform-api:rollback"
  # shellcheck disable=SC2086
  $COMPOSE up -d --no-deps --no-build --force-recreate api || true
}

# shellcheck disable=SC2086
if ! $COMPOSE up -d --no-deps --no-build --force-recreate api; then
  restore_old
  exit 1
fi
BASE=${STK_PLATFORM_URL:-http://127.0.0.1:8000}
ok=0
i=0
while [ "$i" -lt 30 ]; do
  if curl -fsS "$BASE/ready" >/dev/null; then
    ok=1
    break
  fi
  i=$((i + 1))
  sleep 1
done
if [ "$ok" -ne 1 ]; then
  restore_old
  exit 1
fi
exit 0
