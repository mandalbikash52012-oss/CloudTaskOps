#!/usr/bin/env bash
# Stop the local CloudTaskOps demo without deleting data.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose -f docker-compose.platform.yml down
echo "Demo stopped. Data is preserved in the platform-db-data volume."
echo "Restart with: sh scripts/start-demo.sh"
