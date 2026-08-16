#!/usr/bin/env bash
# ==============================================================================
# Aegis Knowledge Compiler — Alembic Migration Runner
# Verifies database availability and applies latest schema migrations.
# ==============================================================================

set -euo pipefail

POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
POSTGRES_USER="${POSTGRES_USER:-aegis_user}"
POSTGRES_DB="${POSTGRES_DB:-aegis_db}"

echo "============================================================"
echo " Aegis Migration Runner"
echo "============================================================"

# Optional wait loop if pg_isready is available
if command -v pg_isready >/dev/null 2>&1; then
    echo "--> Checking PostgreSQL connectivity (${POSTGRES_HOST}:${POSTGRES_PORT})..."
    MAX_RETRIES=30
    COUNT=0
    until pg_isready -h "${POSTGRES_HOST}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" >/dev/null 2>&1; do
        COUNT=$((COUNT + 1))
        if [ "$COUNT" -ge "$MAX_RETRIES" ]; then
            echo " [✗] Timeout waiting for PostgreSQL to be ready." >&2
            exit 1
        fi
        echo "    Waiting for PostgreSQL to be ready (${COUNT}/${MAX_RETRIES})..."
        sleep 1
    done
    echo " [✓] PostgreSQL is ready."
fi

echo "--> Applying Alembic schema migrations (upgrade head)..."
uv run alembic -c migrations/alembic.ini upgrade head

echo "============================================================"
echo " [✓] Alembic Migrations Applied Successfully!"
echo "============================================================"
