# Aegis Production Operations Runbook

This document serves as the operational guide for deploying, maintaining, scaling, backing up, and troubleshooting the Aegis Knowledge Compiler in production environments.

---

## 1. System Architecture & Topology

Aegis is deployed as a distributed, containerized stack composed of stateless API gateways, horizontal background worker daemons, an MCP endpoint, an operator web console, PostgreSQL 18 with pgvector, and S3-compatible object storage.

```
┌─────────────────────────────────────────────────────────────┐
│                      Client Layer                           │
│  - AI Agents (Claude Desktop, Cursor via MCP :8001)         │
│  - Human Operators (Next.js Console :3000)                  │
└──────────────┬──────────────────────────────┬───────────────┘
               │                              │
               ▼                              ▼
┌──────────────────────────────┐ ┌────────────────────────────┐
│      FastAPI Control API     │ │    Read-Only MCP Server    │
│            (:8000)           │ │           (:8001)          │
└──────────────┬───────────────┘ └────────────┬───────────────┘
               │                              │
               ├──────────────────────────────┘
               ▼
┌─────────────────────────────────────────────────────────────┐
│                      Core Data Layer                        │
│  - PostgreSQL 18 + pgvector (:5432)                         │
│  - S3 / MinIO Object Storage (:9000)                        │
└──────────────▲──────────────────────────────▲───────────────┘
               │                              │
┌──────────────┴───────────────┐ ┌────────────┴───────────────┐
│     Worker Daemon (worker-1) │ │   Worker Daemon (worker-2) │
│    + Reconciler (30s cycle)  │ │   + Heartbeat (15s cycle)  │
└──────────────────────────────┘ └────────────────────────────┘
```

---

## 2. Environment Configuration Matrix

All configuration parameters are driven via environment variables or `.env` file.

| Environment Variable | Required | Default Value | Description |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL` | Yes | `postgresql+asyncpg://aegis_user:aegis_password@localhost:5432/aegis_db` | Async SQLAlchemy PostgreSQL connection string. |
| `POSTGRES_HOST` | No | `localhost` | PostgreSQL host for CLI scripts. |
| `POSTGRES_PORT` | No | `5432` | PostgreSQL port. |
| `POSTGRES_USER` | No | `aegis_user` | Database user. |
| `POSTGRES_PASSWORD` | No | `aegis_password` | Database password. |
| `POSTGRES_DB` | No | `aegis_db` | Database name. |
| `S3_ENDPOINT_URL` | Yes | `http://localhost:9000` | S3 API endpoint URL (or AWS S3 endpoint). |
| `S3_BUCKET_NAME` | Yes | `aegis-artifacts` | Immutable artifact bucket name. |
| `S3_ACCESS_KEY_ID` | Yes | `minioadmin` | S3 / MinIO access key ID. |
| `S3_SECRET_ACCESS_KEY`| Yes | `minioadmin` | S3 / MinIO secret access key. |
| `OPENAI_API_KEY` | Yes | - | API key for OpenAI GPT-5.6 and embeddings. |
| `WORKER_ID` | No | `worker-1` | Unique worker instance identifier for leases. |
| `POLL_INTERVAL_SECONDS`| No | `5.0` | Polling cadence for pending processing runs. |
| `RECONCILIATION_INTERVAL_SECONDS` | No | `30.0` | Frequency of automated reconciliation sweep. |
| `STORAGE_BACKEND` | No | `s3` | Storage mode: `s3` (production) or `memory` (test). |

---

## 3. Docker Compose Orchestration

The full Aegis stack is orchestrated using `infra/compose/docker-compose.yml`.

### 3.1 Starting the Entire Stack
```bash
docker compose -f infra/compose/docker-compose.yml up -d
```

### 3.2 Checking Running Containers
```bash
docker compose -f infra/compose/docker-compose.yml ps
```

### 3.3 Viewing Logs
```bash
# Stream logs from all services
docker compose -f infra/compose/docker-compose.yml logs -f

# Stream logs from workers only
docker compose -f infra/compose/docker-compose.yml logs -f worker
```

### 3.4 Stopping the Stack
```bash
docker compose -f infra/compose/docker-compose.yml down
```

---

## 4. Horizontal Worker Scaling & Lease Management

The Aegis background processing architecture is stateless and horizontally scalable. Multiple worker containers can run simultaneously without colliding.

### 4.1 Scaling Workers with Docker Compose
To scale background workers to 4 parallel processing nodes:
```bash
docker compose -f infra/compose/docker-compose.yml up -d --scale worker=4
```

### 4.2 Distributed Lease Mechanics
* **Lease Acquisition**: When a worker picks up a stage execution, it atomically registers its `worker_id` and sets `lease_expires_at = NOW() + 300s` in PostgreSQL.
* **Worker Heartbeats**: Every `15s`, the active worker refreshes its lease.
* **Zero Collision**: If another worker attempts to process the exact same operation key, PostgreSQL raises a lease conflict and the second worker safely skips or waits for completion.

---

## 5. Reconciler Daemon Operation & Heartbeats

The `ReconcilerService` runs automatically every `30s` within the worker process to maintain system resilience.

### Automated Reconciliation Actions
1. **Orphaned Lease Recovery**: Scans for stage runs marked `RUNNING` whose lease has expired (`lease_expires_at < NOW()`). Automatically resets them to `FAILED_RETRYABLE` with an error message indicating worker abandonment.
2. **Artifact Integrity Verification**: Confirms that every `artifact_hash` recorded in PostgreSQL exists in the S3/MinIO bucket. If an artifact is missing, marks the corresponding stage run for recomputation.
3. **Audit Journaling**: Records all reconciliation interventions in the append-only `audit_events` table.

---

## 6. Database Backup & Disaster Recovery

### 6.1 Creating a Full Backup
The backup script generates a timestamped, gzip-compressed PostgreSQL dump and archives S3/MinIO object artifacts.

```bash
./infra/scripts/backup.sh
```

**Output**:
* Database dump: `backups/aegis_db_YYYYMMDD_HHMMSS.sql.gz`
* Artifacts archive: `backups/aegis_artifacts_YYYYMMDD_HHMMSS.tar.gz`

### 6.2 Restoring from Backup
To restore a database and its associated artifacts:

```bash
./infra/scripts/restore.sh \
  backups/aegis_db_20260817_120000.sql.gz \
  backups/aegis_artifacts_20260817_120000.tar.gz
```

### 6.3 Automated Backup Cron Configuration
Add the following cron entry to take daily backups at 02:00 UTC:
```cron
0 2 * * * cd /opt/aegis && ./infra/scripts/backup.sh >> /var/log/aegis_backup.log 2>&1
```

---

## 7. Migration Management with Alembic

All 16 relational database tables are versioned and managed using Alembic.

### 7.1 Applying Migrations
```bash
./infra/scripts/run-migrations.sh
```

### 7.2 Creating a New Migration
When modifying database models in `packages/database/src/aegis_database/models/`:
```bash
uv run alembic -c migrations/alembic.ini revision --autogenerate -m "describe_schema_change"
```

### 7.3 Rolling Back a Migration
```bash
uv run alembic -c migrations/alembic.ini downgrade -1
```

---

## 8. Stack Health Verification

Run the comprehensive health probe to test all stack components:

```bash
./infra/scripts/healthcheck.sh
```

**Expected Output**:
```text
============================================================
 Aegis Stack Healthcheck Status Probe
============================================================
 PostgreSQL 18            : [HEALTHY] Listening on localhost:5432
 MinIO / S3 Storage       : [HEALTHY] Live at http://localhost:9000
 FastAPI Control API      : [HEALTHY] http://localhost:8000/health -> {"status":"healthy",...}
 Next.js Web Console      : [HEALTHY] Responding at http://localhost:3000
 Aegis MCP Server         : [HEALTHY] Port 8001 active
============================================================
 Summary: 5 Passed, 0 Failed
============================================================
```

---

## 9. Crash Recovery & Failure Scenarios

### Scenario A: Worker Killed Mid-Stage (SIGKILL / Out-of-Memory)
1. **State during crash**: Stage run is in `RUNNING` state in PostgreSQL with an active lease.
2. **Detection**: Within 300 seconds, the lease expires.
3. **Resolution**: The Reconciler daemon flags the expired lease, resets the stage to `FAILED_RETRYABLE`, and increments `attempt_count`.
4. **Resumption**: The next available worker claims the stage and resumes compilation without manual operator intervention.

### Scenario B: OpenAI API Outage / Rate Limits (HTTP 429 / 503)
1. **Handling**: Extractor catches transient HTTP errors and applies exponential backoff with jitter.
2. **Persistent Failure**: If retries are exhausted, the stage transitions to `FAILED` with error code `PROVIDER_RATE_LIMIT`.
3. **Recovery**: Once OpenAI service recovers, trigger a retry via the API or Web Console:
   ```bash
   curl -X POST "http://localhost:8000/api/v1/runs/<run_id>/retry"
   ```

### Scenario C: Corrupted or Missing S3 Artifact
1. **Handling**: Reconciler identifies that `artifact_hash` is not reachable in the S3 bucket.
2. **Resolution**: Invalidates the corresponding `idempotency_records` cache entry, forcing re-execution of the producing stage.

---

## 10. Operator Review Queue Resolution Workflow

When knowledge items fail automatic validation (e.g. evidence coverage $< 80\%$ or ungrounded claims), the pipeline routes the item to the review queue:

1. **Review Task Created**: An entry is placed in `review_tasks` with status `PENDING` and reason `UNGROUNDED_CLAIM`.
2. **Operator Inspection**: Operator opens the Web Console at `http://localhost:3000/reviews` or queries `GET /api/v1/reviews`.
3. **Resolution**: Operator evaluates the claim against the video timeline:
   * **Approve**: If the claim is verified by the video context:
     ```bash
     curl -X POST "http://localhost:8000/api/v1/reviews/<task_id>/resolve" \
       -H "Content-Type: application/json" \
       -d '{"decision": "APPROVED", "reviewer_id": "operator-1", "resolution_notes": "Grounding verified manually."}'
     ```
   * **Reject**: If the claim contains hallucinations:
     ```bash
     curl -X POST "http://localhost:8000/api/v1/reviews/<task_id>/resolve" \
       -H "Content-Type: application/json" \
       -d '{"decision": "REJECTED", "reviewer_id": "operator-1", "resolution_notes": "Hallucinated assertion removed."}'
     ```

---

## 11. Troubleshooting & Error Code Dictionary

| Error Code | Root Cause | Recommended Action |
| :--- | :--- | :--- |
| `LEASE_CONFLICT` | Another worker is currently executing the same stage operation. | Normal behavior during scale-out; wait for lease release or completion. |
| `ORPHANED_LEASE_RECOVERED` | A worker crashed while holding a stage lock. | Reconciler automatically reset stage; check worker logs for OOM or segfault. |
| `YOUTUBE_UNAVAILABLE` | Video is private, deleted, or geo-blocked. | Video status set to `UNAVAILABLE`; verify URL accessibility. |
| `TRANSCRIPT_NOT_FOUND` | No subtitles or auto-captions exist for video. | Enqueue video for external Whisper ASR transcription. |
| `VALIDATION_FAILED` | Extracted knowledge item failed schema validation or evidence threshold. | Inspect `review_tasks` queue and resolve or adjust threshold parameters. |
| `STORAGE_OBJECT_MISSING` | Artifact record exists in DB but not found in S3 bucket. | Check S3 bucket permissions; run `./infra/scripts/restore.sh` if data loss occurred. |

---

## 12. End-to-End Playlist Compilation Workflow

Aegis includes a dedicated compilation CLI for executing full 10-stage playlist compilations in a single command, verifying all stages, evidence binding, and MCP query tools.

### 12.1 Running the Playlist Compilation CLI
```bash
uv run python infra/scripts/run_playlist_pipeline.py
```

### 12.2 What Happens During Compilation
1. **Stage 1 (Discover)**: Fetches playlist metadata via `yt-dlp` and inserts playlist/video models.
2. **Stage 2 (Acquire)**: Downloads raw captions (`json3`, `vtt`, or manual subtitles) and video metadata into immutable content-addressed artifacts.
3. **Stage 3 (Evidence)**: Normalizes captions into sub-second evidence timeline cues (`EvidenceModel`).
4. **Stage 4 (Segment)**: Partitions timeline into semantic chunk boundaries.
5. **Stage 5 (Extract)**: Extracts structured knowledge items (Concepts, Facts, Procedures, Rules, Relationships) via `OpenAIKnowledgeExtractor`.
6. **Stage 6 (Bind Evidence)**: Matches claims to source timestamps and evidence IDs with millisecond accuracy.
7. **Stage 7 (Enhance)**: Normalizes taxonomy and eliminates duplicate or ungrounded assertions.
8. **Stage 8 (Validate)**: Applies quality gates (evidence confidence $\ge 0.80$, schema checks).
9. **Stage 9 (Package)**: Persists immutable `KnowledgePackageModel` and links claims.
10. **Stage 10 (Index & Publish)**: Generates dense embeddings (`text-embedding-3-small`), builds full-text search indexes, and publishes the package atomically.
11. **MCP Verification**: Executes live MCP tool calls (`search_knowledge`, `get_knowledge`, `get_evidence`, `search_sources`, `get_source`) against the newly published knowledge.

---

## 13. Unified Aegis CLI & Release Operations

Aegis includes a unified command-line tool `aegis` for operations, development, and debugging.

### 13.1 CLI Commands Quick Reference

```bash
# Run system diagnostics
uv run aegis doctor

# Safe configuration initialization
uv run aegis init

# Compile playlist or single video
uv run aegis ingest "https://youtube.com/playlist?list=..."

# Run read-only MCP server (port 8001 or stdio)
uv run aegis mcp --port 8001
uv run aegis mcp --stdio

# Run FastAPI Control API
uv run aegis api --port 8000

# Run Background Worker & Reconciler Daemon
uv run aegis worker

# Run Continuous Evaluation Loop
uv run aegis eval --list-cases

# Run Alembic Database Migrations
uv run aegis migrate

# Backup and Restore
uv run aegis backup --backup-dir ./backups
uv run aegis restore backups/aegis_db_YYYYMMDD_HHMMSS.sql.gz
```

### 13.2 Automated One-Liner Bootstrap (curl)

For new environments and operator onboarding:
```bash
curl -fsSL https://raw.githubusercontent.com/Demi8-patch/aegis/main/install.sh | bash
```


### 13.3 Release & Distribution

Aegis packages and distributions are built using `uv build`:
```bash
# Build wheel and source distributions
uv build

# Publish to PyPI
uv publish
```


