#!/usr/bin/env bash
# Dump the AquaTrack database from the running db container.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] && set -a && . ./.env && set +a
mkdir -p backups
FILE="backups/aquatrack-$(date +%Y%m%d-%H%M%S).sql"
docker compose exec -T db mysqldump -uroot -p"${DB_ROOT_PASSWORD:-rootpw}" --no-tablespaces "${DB_NAME:-aquatrack}" > "$FILE"
echo "Backup written to $FILE ($(wc -c < "$FILE") bytes)"
