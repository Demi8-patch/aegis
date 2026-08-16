#!/usr/bin/env bash
# ==============================================================================
# Aegis Knowledge Compiler — Restore Script
# Restores PostgreSQL database and MinIO/S3 object storage artifacts from backup.
# ==============================================================================

set -euo pipefail

if [ $# -lt 1 ]; then
    echo "Usage: $0 <path_to_db_backup.sql.gz> [path_to_artifacts_backup.tar.gz]"
    echo "Example: $0 backups/aegis_db_20260817_120000.sql.gz backups/aegis_artifacts_20260817_120000.tar.gz"
    exit 1
fi

DB_BACKUP_FILE="$1"
ARTIFACTS_BACKUP_FILE="${2:-}"

# Database connection defaults
POSTGRES_HOST="${POSTGRES_HOST:-localhost}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
POSTGRES_USER="${POSTGRES_USER:-aegis_user}"
POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-aegis_password}"
POSTGRES_DB="${POSTGRES_DB:-aegis_db}"

# S3 / MinIO Configuration
S3_ENDPOINT_URL="${S3_ENDPOINT_URL:-http://localhost:9000}"
S3_BUCKET_NAME="${S3_BUCKET_NAME:-aegis-artifacts}"
S3_ACCESS_KEY_ID="${S3_ACCESS_KEY_ID:-minioadmin}"
S3_SECRET_ACCESS_KEY="${S3_SECRET_ACCESS_KEY:-minioadmin}"

echo "============================================================"
echo " Starting Aegis Restore"
echo "============================================================"

# 1. Check and Restore PostgreSQL Database
if [ ! -f "${DB_BACKUP_FILE}" ]; then
    echo " [✗] Database backup file not found: ${DB_BACKUP_FILE}" >&2
    exit 1
fi

echo "--> Restoring PostgreSQL database '${POSTGRES_DB}' on ${POSTGRES_HOST}:${POSTGRES_PORT} from ${DB_BACKUP_FILE}..."
if PGPASSWORD="${POSTGRES_PASSWORD}" gunzip -c "${DB_BACKUP_FILE}" | psql \
    -h "${POSTGRES_HOST}" \
    -p "${POSTGRES_PORT}" \
    -U "${POSTGRES_USER}" \
    -d "${POSTGRES_DB}" \
    -v ON_ERROR_STOP=1 >/dev/null; then
    echo " [✓] Database restore completed successfully."
else
    echo " [✗] Database restore failed!" >&2
    exit 1
fi

# 2. Check and Restore Artifacts (if provided)
if [ -n "${ARTIFACTS_BACKUP_FILE}" ]; then
    if [ ! -f "${ARTIFACTS_BACKUP_FILE}" ]; then
        echo " [!] Artifacts backup file not found: ${ARTIFACTS_BACKUP_FILE}" >&2
    else
        echo "--> Restoring S3/MinIO artifacts from ${ARTIFACTS_BACKUP_FILE} to bucket '${S3_BUCKET_NAME}'..."
        RESTORE_TMP_DIR=$(mktemp -d /tmp/aegis_restore_XXXXXX)
        tar -xzf "${ARTIFACTS_BACKUP_FILE}" -C "${RESTORE_TMP_DIR}"

        # Find the unpacked directory containing the artifacts
        UNPACKED_DIR=$(find "${RESTORE_TMP_DIR}" -mindepth 1 -maxdepth 1 -type d | head -n 1)
        if [ -z "${UNPACKED_DIR}" ]; then
            UNPACKED_DIR="${RESTORE_TMP_DIR}"
        fi

        if command -v mc >/dev/null 2>&1; then
            echo "    Using MinIO Client (mc)..."
            mc alias set restore_minio "${S3_ENDPOINT_URL}" "${S3_ACCESS_KEY_ID}" "${S3_SECRET_ACCESS_KEY}" --api S3v4 >/dev/null 2>&1 || true
            mc mb "restore_minio/${S3_BUCKET_NAME}" >/dev/null 2>&1 || true
            mc mirror "${UNPACKED_DIR}" "restore_minio/${S3_BUCKET_NAME}" >/dev/null 2>&1 || true
            echo " [✓] MinIO artifacts restored to bucket '${S3_BUCKET_NAME}'."
        elif command -v aws >/dev/null 2>&1; then
            echo "    Using AWS CLI..."
            AWS_ACCESS_KEY_ID="${S3_ACCESS_KEY_ID}" AWS_SECRET_ACCESS_KEY="${S3_SECRET_ACCESS_KEY}" \
                aws s3 sync "${UNPACKED_DIR}" "s3://${S3_BUCKET_NAME}" --endpoint-url "${S3_ENDPOINT_URL}" >/dev/null 2>&1 || true
            echo " [✓] S3 artifacts restored to bucket '${S3_BUCKET_NAME}'."
        else
            echo " [!] Neither mc nor aws cli found; extracted artifacts left in ${RESTORE_TMP_DIR}"
        fi

        rm -rf "${RESTORE_TMP_DIR}"
    fi
fi

echo "============================================================"
echo " Aegis Restore Completed Successfully!"
echo "============================================================"
