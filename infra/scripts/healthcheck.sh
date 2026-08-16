#!/usr/bin/env bash
# ==============================================================================
# Aegis Knowledge Compiler — Stack Healthcheck Script
# Verifies the operational status of all services across the Aegis stack.
# ==============================================================================

set -uo pipefail

API_URL="${API_URL:-http://localhost:8000}"
MCP_URL="${MCP_URL:-http://localhost:8001}"
WEB_URL="${WEB_URL:-http://localhost:3000}"
MINIO_URL="${S3_ENDPOINT_URL:-http://localhost:9000}"
POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
POSTGRES_USER="${POSTGRES_USER:-aegis_user}"
POSTGRES_DB="${POSTGRES_DB:-aegis_db}"

PASSED=0
FAILED=0

echo "============================================================"
echo " Aegis Stack Healthcheck Status Probe"
echo "============================================================"

check_service() {
    local name="$1"
    local status="$2"
    local details="$3"

    if [ "$status" -eq 0 ]; then
        printf " %-24s : \033[32m[HEALTHY]\033[0m %s\n" "$name" "$details"
        PASSED=$((PASSED + 1))
    else
        printf " %-24s : \033[31m[UNHEALTHY]\033[0m %s\n" "$name" "$details"
        FAILED=$((FAILED + 1))
    fi
}

# 1. PostgreSQL Check
if command -v pg_isready >/dev/null 2>&1; then
    if pg_isready -h "${POSTGRES_HOST}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" >/dev/null 2>&1; then
        check_service "PostgreSQL 18" 0 "Listening on ${POSTGRES_HOST}:${POSTGRES_PORT}"
    else
        check_service "PostgreSQL 18" 1 "Connection refused on ${POSTGRES_HOST}:${POSTGRES_PORT}"
    fi
else
    # Fallback to python psycopg/asyncpg or nc
    if (echo > /dev/tcp/${POSTGRES_HOST}/${POSTGRES_PORT}) >/dev/null 2>&1; then
        check_service "PostgreSQL Port" 0 "TCP port open on ${POSTGRES_HOST}:${POSTGRES_PORT}"
    else
        check_service "PostgreSQL Port" 1 "Port closed on ${POSTGRES_HOST}:${POSTGRES_PORT}"
    fi
fi

# 2. MinIO / S3 Check
if curl -sf "${MINIO_URL}/minio/health/live" >/dev/null 2>&1; then
    check_service "MinIO / S3 Storage" 0 "Live at ${MINIO_URL}"
elif (echo > /dev/tcp/localhost/9000) >/dev/null 2>&1; then
    check_service "MinIO / S3 Storage" 0 "Port open at ${MINIO_URL}"
else
    check_service "MinIO / S3 Storage" 1 "Unreachable at ${MINIO_URL}"
fi

# 3. FastAPI Control API Check
if API_RES=$(curl -sf "${API_URL}/health" 2>/dev/null); then
    check_service "FastAPI Control API" 0 "${API_URL}/health -> ${API_RES}"
else
    check_service "FastAPI Control API" 1 "Not responding at ${API_URL}/health"
fi

# 4. Operator Web Console Check
if curl -sf -I "${WEB_URL}" >/dev/null 2>&1; then
    check_service "Next.js Web Console" 0 "Responding at ${WEB_URL}"
else
    check_service "Next.js Web Console" 1 "Not responding at ${WEB_URL}"
fi

# 5. MCP Server Check
if (echo > /dev/tcp/localhost/8001) >/dev/null 2>&1; then
    check_service "Aegis MCP Server" 0 "Port 8001 active"
else
    check_service "Aegis MCP Server" 1 "Port 8001 inactive"
fi

echo "============================================================"
echo " Summary: ${PASSED} Passed, ${FAILED} Failed"
echo "============================================================"

if [ "$FAILED" -gt 0 ]; then
    exit 1
fi
exit 0
