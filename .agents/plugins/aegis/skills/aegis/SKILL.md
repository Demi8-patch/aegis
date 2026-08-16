---
name: aegis
description: >-
  Compiles instructional video content (YouTube playlists/videos) into structured, evidence-grounded, verified knowledge packages and queries Aegis MCP tools (search_knowledge, get_knowledge, get_evidence, search_sources, get_source). Use when ingesting video playlists, compiling durable knowledge with timestamped evidence citations, running Aegis pipeline stages, or querying the Aegis knowledge base via MCP.
risk: safe
source: project
---

# Aegis — Agent-Ready Knowledge Compiler Skill

## Overview

**Aegis** converts instructional video content (starting with YouTube playlists in v1) into versioned, structured, and evidence-grounded knowledge packages exposed via the Model Context Protocol (MCP 2026-07-28).

All compiled knowledge is backed by:
1. **Deterministic 10-Stage Pipeline**: Discover $\rightarrow$ Acquire $\rightarrow$ Evidence $\rightarrow$ Segment $\rightarrow$ Structure $\rightarrow$ Bind Evidence $\rightarrow$ Enhance $\rightarrow$ Validate $\rightarrow$ Index $\rightarrow$ Publish.
2. **Deterministic Idempotency**: `SHA256(source + stage + version + config + provider + model)`.
3. **PostgreSQL 18 + pgvector Single Source of Truth**: Relational state, vector embeddings, full-text tsvector, and worker leases.
4. **Immutable Content-Addressed Storage**: Artifacts stored in S3/MinIO keyed by SHA256 hashes.
5. **Read-Only MCP Server**: 5 tools to search and retrieve knowledge, citations, and source evidence.

---

## When to Use

Use this skill when you need to:
- Ingest a YouTube playlist or video and compile it into structured, verified knowledge packages.
- Query compiled knowledge items, procedures, concepts, or rules using MCP tools.
- Retrieve exact video timestamp citations and transcript evidence for a factual claim.
- Inspect, debug, or advance individual stages in the Aegis 10-stage execution pipeline.
- Manage worker leases, run reconciliations, or perform database migrations and health checks.

---

## Core Workflows

### 1. Ingesting & Compiling a Playlist (End-to-End)

To run the complete 10-stage pipeline on a playlist:

1. **Ensure stack dependencies are up**:
   ```bash
   ./infra/scripts/healthcheck.sh
   ```
2. **Execute the playlist pipeline runner**:
   ```bash
   uv run python infra/scripts/run_playlist_pipeline.py
   ```
3. **Verify compilation outputs**:
   - Check the terminal output for publication logs and package IDs.
   - Verify that all 10 stages completed successfully without unhandled errors.

### 2. Querying Knowledge & Evidence via MCP Tools

Aegis exposes 5 read-only MCP tools:

| MCP Tool | Purpose | Key Arguments |
|---|---|---|
| `search_knowledge` | Hybrid vector + lexical search across published knowledge items | `query` (str), `item_types` (list[str], opt), `min_confidence` (float), `limit` (int) |
| `get_knowledge` | Fetches a structured knowledge item by UUID with citations and relationships | `knowledge_id` (str UUID) |
| `get_evidence` | Fetches raw transcript segment, start/end video seconds, and confidence | `evidence_id` (str UUID) |
| `search_sources` | Searches imported playlists and videos by title, URL, or channel | `query` (str), `limit` (int) |
| `get_source` | Fetches source metadata, video duration, and published package versions | `source_id` (str UUID) |

#### MCP Tool Example Calls

* **Search Knowledge**:
  ```python
  search_knowledge(query="LangGraph state machine architecture", limit=5)
  ```
* **Retrieve Knowledge Details**:
  ```python
  get_knowledge(knowledge_id="3fa85f64-5717-4562-b3fc-2c963f66afa6")
  ```
* **Inspect Source Evidence**:
  ```python
  get_evidence(evidence_id="c9b2f1e4-6a8b-4b12-8e7c-5d3a1f9e2b4d")
  ```

### 3. Running the Self-Growing Evaluation Loop

Aegis includes an active learning evaluation loop that evaluates compiler output, tracks quality metrics (Recall@5, Precision@5, Evidence Hit Rate, Citation Correctness), and dynamically expands its regression test dataset upon discovering failures:

```bash
# Run the evaluation loop
./infra/scripts/run_eval.sh

# List registered benchmark cases
uv run python infra/scripts/run_eval_loop.py --list-cases

# Record a new failure case into the dataset
uv run python infra/scripts/run_eval_loop.py --record-failure "What is Paxos consensus?" --failure-mode RETRIEVAL_MISS
```

### 4. Running Services Locally

Start individual Aegis services for development, testing, or UI exploration:

```bash
# Terminal 1: FastAPI Control REST API (:8000)
uv run uvicorn aegis_api.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Worker Daemon & Reconciler
uv run python -m aegis_worker.main

# Terminal 3: Read-Only MCP Server (:8001 / stdio)
uv run python -m aegis_mcp.server

# Terminal 4: Next.js Operator Web Console (:3000)
pnpm --filter aegis-web dev
```

### 5. Database Migrations & Disaster Recovery

* **Apply Alembic Migrations**:
  ```bash
  ./infra/scripts/run-migrations.sh
  ```
* **Create Full Backup (PostgreSQL + MinIO Artifacts)**:
  ```bash
  ./infra/scripts/backup.sh
  ```
* **Restore from Backup**:
  ```bash
  ./infra/scripts/restore.sh backups/aegis_db_YYYYMMDD_HHMMSS.sql.gz backups/aegis_artifacts_YYYYMMDD_HHMMSS.tar.gz
  ```

### 6. Running Tests & Quality Verification

Always execute test suites to verify system integrity:

```bash
# Run complete test suite (79 tests)
uv run pytest tests/

# Run unit tests only
uv run pytest tests/unit/

# Run evaluation suite
uv run pytest tests/evaluation/

# Run recovery and crash injection tests
uv run pytest tests/recovery/

# Run Ruff linter and formatter validation
uv run ruff check .
```


---

## Detailed References

For in-depth architectural specifications and subcomponent guides, refer to:
- [Pipeline Stages & State Machine](references/pipeline-stages.md) — Specification for the 10 pipeline stages, idempotency keys, and stage transitions.
- [MCP Tools Reference](references/mcp-tools.md) — Comprehensive schema, parameter definitions, and response structures for the 5 MCP tools.
- [Database Models & Storage](references/database-and-storage.md) — SQLAlchemy 2.0 async models, 16 tables, pgvector HNSW indexing, and content-addressed storage.
- [Commands & Workflows](references/commands-and-workflows.md) — Operational runbook for worker leases, crash recovery, and healthchecks.

---

## Helper Scripts

Executable helper scripts located in `scripts/`:
- [`scripts/run_pipeline.sh`](scripts/run_pipeline.sh) — Runs the end-to-end playlist compiler.
- [`scripts/healthcheck.sh`](scripts/healthcheck.sh) — Verifies database, storage, and API health.

---

## Verification Checklist

Before considering an Aegis compilation or code modification complete:
- [ ] Database migrations applied cleanly (`./infra/scripts/run-migrations.sh`).
- [ ] All 10 pipeline stages executed with valid `COMPLETED` statuses.
- [ ] No ungrounded claims: Every published knowledge item has bound evidence IDs.
- [ ] MCP tools return valid responses for compiled knowledge items.
- [ ] `uv run pytest tests/` passes with 0 failures.
- [ ] `uv run ruff check .` reports no lint errors.
- [ ] Domain boundaries respected: `packages/domain` contains zero external dependencies.

---

## Limitations

- v1 input adapter focuses on instructional YouTube playlists and videos.
- Video audio acquisition requires valid network access or cached transcripts in MinIO.
- External OpenAI embeddings and LLM extraction require valid `OPENAI_API_KEY` configuration.
- The MCP server is strictly read-only; mutations must be triggered via the REST Control API or pipeline CLI.
