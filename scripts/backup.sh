#!/bin/sh
# Back up the authenticated platform's PostgreSQL database.
# Usage: sh scripts/backup.sh [output-file]
set -eu
OUTPUT="${1:-./platform-backup-$(date +%Y%m%d-%H%M%S).sql}"
COMPOSE="docker compose -f docker-compose.platform.yml"
DB_USER="${POSTGRES_USER:-cloudtaskops}"
DB_NAME="${POSTGRES_DB:-cloudtaskops}"
$COMPOSE exec -T postgres pg_dump -U "$DB_USER" -d "$DB_NAME" --clean --if-exists > "$OUTPUT"
echo "Backup written to: $OUTPUT"
