# Commands & Operations Workflows Reference

Operational runbook and developer commands for managing Aegis pipelines, workers, and infrastructure.

---

## 1. Environment Setup

```bash
# Clone and setup python & node environments
cp .env.example .env
uv sync
pnpm install
```

---

## 2. Running Local Stack with Docker Compose

```bash
# Launch PostgreSQL 18 (pgvector) and MinIO
docker compose -f infra/compose/docker-compose.yml up -d

# Run database migrations
./infra/scripts/run-migrations.sh

# Run health check
./infra/scripts/healthcheck.sh
```

---

## 3. Launching Services Individually

```bash
# FastAPI Control REST API
uv run uvicorn aegis_api.main:app --host 0.0.0.0 --port 8000 --reload

# Background Worker & Lease Reconciler Daemon
uv run python -m aegis_worker.main

# Read-Only MCP Server
uv run python -m aegis_mcp.server

# Next.js Operator Web Console
pnpm --filter aegis-web dev
```

---

## 4. End-to-End Playlist Pipeline CLI

Execute the full 10-stage compiler against a playlist:

```bash
uv run python infra/scripts/run_playlist_pipeline.py
```

---

## 5. Self-Growing Evaluation Loop

```bash
# Run the continuous evaluation loop
./infra/scripts/run_eval.sh

# List registered benchmark and failure cases
uv run python infra/scripts/run_eval_loop.py --list-cases

# Record an external failure to grow the test suite
uv run python infra/scripts/run_eval_loop.py --record-failure "What is Paxos consensus?" --failure-mode RETRIEVAL_MISS
```

---

## 6. Worker Lease Management & Reconciliation

The background worker periodically executes the `Reconciler` loop:
1. Identifies `IN_PROGRESS` stages whose worker lease has expired (`now() - lease_acquired_at > lease_timeout_seconds`).
2. Recovers the stage status to `PENDING` or `RETRYABLE` with an incremented retry counter.
3. Re-leases the stage to available workers without duplicating side effects.

---

## 7. Backup and Disaster Recovery

### Backup Database & Object Storage
```bash
./infra/scripts/backup.sh
# Output saved to: backups/aegis_db_YYYYMMDD_HHMMSS.sql.gz and backups/aegis_artifacts_YYYYMMDD_HHMMSS.tar.gz
```

### Restore Database & Object Storage
```bash
./infra/scripts/restore.sh backups/aegis_db_<timestamp>.sql.gz backups/aegis_artifacts_<timestamp>.tar.gz
```

---

## 8. Quality Assurance & Testing

```bash
# Full test suite (79 tests)
uv run pytest tests/

# Test categories
uv run pytest tests/unit/
uv run pytest tests/integration/
uv run pytest tests/contract/
uv run pytest tests/recovery/
uv run pytest tests/evaluation/

# Code quality and style checks
uv run ruff check .
uv run ruff format --check .
```

