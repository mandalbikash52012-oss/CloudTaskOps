#!/usr/bin/env bash
# Quick status report for the local CloudTaskOps environment.
set -uo pipefail
cd "$(dirname "$0")/.."

echo "=== Git ==="
printf 'branch: %s\n' "$(git branch --show-current)"
printf 'commit: %s\n' "$(git rev-parse --short HEAD)"
if [ -z "$(git status --porcelain)" ]; then echo "tree: clean"; else echo "tree: modified"; git status --short; fi

echo "=== Local endpoints ==="
for path in /platform/health /platform/ready /platform/metrics /login; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://127.0.0.1:8001${path}" 2>/dev/null || echo down)
  printf '8001%s -> %s\n' "$path" "$code"
done

echo "=== Containers ==="
docker compose -f docker-compose.platform.yml ps --format '{{.Name}}: {{.Status}}' 2>/dev/null || echo "Compose unavailable"

echo "=== Public links ==="
for url in \
  https://cloudtaskops.onrender.com/health \
  https://mandalbikash52012-oss.github.io/CloudTaskOps/ \
  https://github.com/mandalbikash52012-oss/CloudTaskOps; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 30 "$url" 2>/dev/null || echo down)
  printf '%s -> %s\n' "$url" "$code"
done
