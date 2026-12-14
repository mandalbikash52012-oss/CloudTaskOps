#!/usr/bin/env bash
# One-command local demonstration for CloudTaskOps v2.
# Safe on a MacBook Air M4: all admin interfaces bind to localhost.
set -euo pipefail

cd "$(dirname "$0")/.."
COMPOSE_FILE="docker-compose.platform.yml"
URL="http://127.0.0.1:8001"

echo "== CloudTaskOps v2 local demo =="
for tool in docker curl; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "MISSING: $tool. Install it and retry." >&2
    exit 2
  fi
done
if ! docker compose version >/dev/null 2>&1; then
  echo "MISSING: docker compose plugin." >&2
  exit 2
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon is not running. Starting Docker Desktop..."
  open -a Docker 2>/dev/null || true
  for _ in $(seq 1 60); do
    docker info >/dev/null 2>&1 && break
    sleep 2
  done
  if ! docker info >/dev/null 2>&1; then
    echo "Docker daemon still unavailable." >&2
    exit 2
  fi
fi

mkdir -p instance
if [ ! -f instance/demo.env ]; then
  umask 077
  {
    printf 'PLATFORM_SECRET_KEY=%s\n' "$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
    printf 'GITHUB_WEBHOOK_SECRET=%s\n' "$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
    printf 'WEBHOOK_WORKSPACE_ID=1\n'
  } > instance/demo.env
  echo "Generated local-only instance/demo.env (gitignored)."
fi
set -a
# shellcheck disable=SC1091
. ./instance/demo.env
set +a
if [ -z "${GITHUB_WEBHOOK_SECRET:-}" ]; then
  printf 'GITHUB_WEBHOOK_SECRET=%s\n' "$(python3 -c 'import secrets; print(secrets.token_hex(24))')" >> instance/demo.env
  # shellcheck disable=SC1091
  . ./instance/demo.env
fi
export PLATFORM_SECRET_KEY GITHUB_WEBHOOK_SECRET

echo "== Starting PostgreSQL, app and worker =="
docker compose -f "$COMPOSE_FILE" up -d --build

echo "== Waiting for database readiness =="
for _ in $(seq 1 60); do
  status=$(docker inspect --format '{{.State.Health.Status}}' cloudtaskops-postgres 2>/dev/null || true)
  [ "$status" = "healthy" ] && break
  sleep 2
done
if [ "$status" != "healthy" ]; then
  echo "Database failed to become healthy: $status" >&2
  docker compose -f "$COMPOSE_FILE" logs postgres | tail -40 >&2
  exit 1
fi

echo "== Applying safe migrations / preparing demo workspace =="
docker compose -f "$COMPOSE_FILE" exec -T app python platform_cli.py init-db
docker compose -f "$COMPOSE_FILE" exec -T app python platform_cli.py seed-demo
docker compose -f "$COMPOSE_FILE" exec -T app python platform_cli.py seed-showcase

echo "== Verifying application health =="
for _ in $(seq 1 40); do
  code=$(curl -s -o /dev/null -w '%{http_code}' "$URL/platform/health" || true)
  [ "$code" = "200" ] && break
  sleep 2
done
if [ "$code" != "200" ]; then
  echo "Health check failed (HTTP $code)." >&2
  docker compose -f "$COMPOSE_FILE" logs app | tail -40 >&2
  exit 1
fi

echo "READY: $URL/"
echo "Login page: $URL/login"
if [ -f instance/demo-credentials.txt ]; then
  echo "Local credentials: instance/demo-credentials.txt (do not commit)"
else
  echo "Demo records already existed; credentials were not overwritten."
fi
echo "Stop with: sh scripts/stop-demo.sh"

if command -v open >/dev/null 2>&1; then
  open "$URL/" || true
fi
