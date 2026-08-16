#!/usr/bin/env bash
# ==============================================================================
# Aegis Knowledge Compiler — Backup Script
# Creates a compressed PostgreSQL database dump and syncs S3/MinIO artifacts.
# ==============================================================================

set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-./backups}"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
DB_BACKUP_FILE="${BACKUP_DIR}/aegis_db_${TIMESTAMP}.sql.gz"
STORAGE_BACKUP_DIR="${BACKUP_DIR}/aegis_artifacts_${TIMESTAMP}"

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

mkdir -p "$BACKUP_DIR"

echo "============================================================"
echo " Starting Aegis Backup [${TIMESTAMP}]"
echo "============================================================"

# 1. PostgreSQL Database Dump
echo "--> Dumping PostgreSQL database '${POSTGRES_DB}' from ${POSTGRES_HOST}:${POSTGRES_PORT}..."
if PGPASSWORD="${POSTGRES_PASSWORD}" pg_dump \
    -h "${POSTGRES_HOST}" \
    -p "${POSTGRES_PORT}" \
    -U "${POSTGRES_USER}" \
    -d "${POSTGRES_DB}" \
    --clean --if-exists --no-owner --no-privileges | gzip > "${DB_BACKUP_FILE}"; then
    DB_SIZE=$(du -h "${DB_BACKUP_FILE}" | cut -f1)
    echo " [✓] Database backup created: ${DB_BACKUP_FILE} (${DB_SIZE})"
else
    echo " [✗] Database backup failed!" >&2
    exit 1
fi

# 2. S3/MinIO Artifacts Backup
echo "--> Backing up artifacts from bucket '${S3_BUCKET_NAME}'..."
mkdir -p "${STORAGE_BACKUP_DIR}"

if command -v mc >/dev/null 2>&1; then
    echo "    Using MinIO Client (mc)..."
    mc alias set backup_minio "${S3_ENDPOINT_URL}" "${S3_ACCESS_KEY_ID}" "${S3_SECRET_ACCESS_KEY}" --api S3v4 >/dev/null 2>&1 || true
    if mc mirror "backup_minio/${S3_BUCKET_NAME}" "${STORAGE_BACKUP_DIR}" >/dev/null 2>&1; then
        tar -czf "${STORAGE_BACKUP_DIR}.tar.gz" -C "${BACKUP_DIR}" "aegis_artifacts_${TIMESTAMP}"
        rm -rf "${STORAGE_BACKUP_DIR}"
        echo " [✓] Artifacts backup created: ${STORAGE_BACKUP_DIR}.tar.gz"
    else
        echo " [!] MinIO mirror encountered warnings or bucket was empty."
    fi
elif command -v aws >/dev/null 2>&1; then
    echo "    Using AWS CLI..."
    if AWS_ACCESS_KEY_ID="${S3_ACCESS_KEY_ID}" AWS_SECRET_ACCESS_KEY="${S3_SECRET_ACCESS_KEY}" \
        aws s3 sync "s3://${S3_BUCKET_NAME}" "${STORAGE_BACKUP_DIR}" --endpoint-url "${S3_ENDPOINT_URL}" >/dev/null 2>&1; then
        tar -czf "${STORAGE_BACKUP_DIR}.tar.gz" -C "${BACKUP_DIR}" "aegis_artifacts_${TIMESTAMP}"
        rm -rf "${STORAGE_BACKUP_DIR}"
        echo " [✓] Artifacts backup created: ${STORAGE_BACKUP_DIR}.tar.gz"
    else
        echo " [!] AWS S3 sync encountered warnings or bucket was empty."
    fi
elif [ -d "./data/minio" ]; then
    echo "    Found local MinIO data directory. Archiving..."
    tar -czf "${STORAGE_BACKUP_DIR}.tar.gz" -C "./data" minio
    rm -rf "${STORAGE_BACKUP_DIR}"
    echo " [✓] Local storage backup created: ${STORAGE_BACKUP_DIR}.tar.gz"
else
    echo " [i] Neither mc nor aws cli found; skipping object storage synchronization."
    rm -rf "${STORAGE_BACKUP_DIR}"
fi

echo "============================================================"
echo " Aegis Backup Completed Successfully!"
echo " Files saved to: ${BACKUP_DIR}"
echo "============================================================"
