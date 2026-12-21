#!/usr/bin/env bash
# Restore a dump:  ./scripts/restore.sh backups/aquatrack-xxxx.sql
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a
FILE="${1:?Usage: restore.sh <file.sql>}"
docker compose exec -T db mysql -uroot -p"${DB_ROOT_PASSWORD:-rootpw}" "${DB_NAME:-aquatrack}" < "$FILE"
echo "Restored from $FILE"
