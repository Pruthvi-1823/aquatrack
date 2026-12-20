#!/bin/sh
set -e
# Optionally load demo data (idempotent: seed.py skips if data already exists)
if [ "$SEED_DEMO" = "true" ]; then
  echo "[entrypoint] seeding demo data..."
  python seed.py
fi
exec "$@"
