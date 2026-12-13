#!/bin/sh
# Restore a PostgreSQL backup into the authenticated platform database.
# WARNING: this overwrites existing data. Use only on local/demo environments.
# Usage: sh scripts/restore.sh <backup-file>
set -eu
if [ -z "${1:-}" ]; then
  echo "Usage: sh scripts/restore.sh <backup-file>" >&2
  exit 2
fi
INPUT="$1"
COMPOSE="docker compose -f docker-compose.platform.yml"
DB_USER="${POSTGRES_USER:-cloudtaskops}"
DB_NAME="${POSTGRES_DB:-cloudtaskops}"
printf 'This will overwrite the local database. Continue? [y/N] '
read -r answer
case "$answer" in
  y|Y) ;;
  *) echo "Cancelled."; exit 0 ;;
esac
# A --clean dump from the source cluster may reference the source role.
BACKUP_ROLE="${BACKUP_ROLE:-cloudtaskops}"
$COMPOSE exec -T postgres psql -U "$DB_USER" -d "$DB_NAME" -c \
  "DO \$\$ BEGIN IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='$BACKUP_ROLE') THEN CREATE ROLE $BACKUP_ROLE LOGIN; END IF; END \$\$;" >/dev/null
$COMPOSE exec -T postgres psql -U "$DB_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 < "$INPUT"
echo "Restore completed from: $INPUT"
