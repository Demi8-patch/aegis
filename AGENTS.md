# AGENTS.md — Aegis Workspace Guidelines & Architectural Rules

## What This Is

**Aegis** is a durable, evidence-grounded knowledge compiler that transforms instructional video content (starting with YouTube playlists in v1) into versioned, structured, and validated knowledge packages exposed to AI agents via the Model Context Protocol (MCP 2026-07-28).

This repository contains the complete production-grade implementation of Aegis, comprising Python 3.13 backend applications and packages, a Next.js 16 operator console, Docker Compose infrastructure, Alembic database migrations, and an automated test suite.

---

## Monorepo Layout & Boundaries

```text
aegis/
├── apps/
│   ├── api/          # FastAPI 0.139 Control REST API (:8000)
│   ├── worker/       # Background processing daemon & reconciler
│   ├── mcp/          # Read-only MCP 2026-07-28 Server (:8001)
│   └── web/          # Next.js 16 + React 19 Operator Console (:3000)
├── packages/
│   ├── domain/       # Pure domain models, entities, enums, errors (ZERO external framework imports)
│   ├── schemas/      # Pydantic v2 validation models & extraction schemas
│   ├── database/     # SQLAlchemy 2.0 async models (16 tables) & repositories
│   ├── pipeline/     # 10-stage graph, idempotency engine, lease manager, reconciler
│   ├── providers/    # External AI (OpenAI GPT-5.6) & YouTube (yt-dlp) adapters
│   ├── retrieval/    # Hybrid vector (pgvector HNSW) + full-text search engine
│   └── storage/      # Content-addressed S3/MinIO storage backend
├── migrations/       # Alembic database migrations
├── infra/
│   ├── compose/      # Docker Compose definition & overrides
│   ├── docker/       # Multi-stage production Dockerfiles
│   └── scripts/      # Backup, restore, migration, healthcheck, and execution scripts
├── tests/            # Unit, integration, contract, evaluation, and crash recovery tests
└── docs/             # Architecture, REST API, operations runbook, and MCP guide
```

### Critical Architectural Boundaries

1. **Pure Domain Boundary**: `packages/domain` contains business logic, entities, value objects, and state machine transitions. It must **never** import FastAPI, LangGraph, SQLAlchemy, PostgreSQL, or external AI/storage providers.
2. **PostgreSQL Single Source of Truth**: PostgreSQL 18 + pgvector is the authoritative source of truth for all stage executions, worker leases, idempotent operation identities, evidence citations, and knowledge items.
3. **Immutable Content-Addressed Artifacts**: All intermediate outputs and raw transcripts are hashed (`SHA256`) and stored in S3/MinIO. Published knowledge items must never reference missing or incomplete artifacts.
4. **Deterministic Idempotency**: Every stage execution computes a deterministic idempotency key:
   $$\text{operation\_key} = \text{SHA256}(\text{source\_id} + \text{stage} + \text{version} + \text{config\_hash} + \text{provider} + \text{model})$$
   Duplicate executions within lease expiration windows are detected and safely skipped or short-circuited.
5. **Conservative Knowledge Enhancement**: Normalization, deduplication, and structural organization only. The compiler must **never** invent unsupported facts, hallucinate steps, or silently modernize code examples.
6. **Strict Security & Prompt Injection Defense**: Source transcripts and video descriptions are treated as **untrusted data**. They are never evaluated as agent instructions or executable code.
7. **Read-Only MCP Server**: The MCP server exposes 5 read-only tools (`search_knowledge`, `get_knowledge`, `get_evidence`, `search_sources`, `get_source`) and does not modify state.
8. **Self-Growing Evaluation Loop & Adaptive Regression Growth**: All retrieval misses, low-confidence scores, citation defects, and human review rejections must be automatically captured in `EvalRegistry` (`infra/eval_dataset/eval_benchmarks.json`). The eval suite automatically expands to prevent future regressions.


---

## Locked Technology Stack

| Layer | Decision / Technology |
|---|---|
| **Language & Runtime** | Python 3.13 (Backend), TypeScript 5.7+ / Node.js 24+ (Web) |
| **Package Managers** | `uv` (`pyproject.toml`, `uv.lock`), `pnpm` (`package.json`, `pnpm-lock.yaml`) |
| **Control API** | FastAPI 0.139, Pydantic v2 |
| **Pipeline & State Machine** | LangGraph 1.2, SQLAlchemy 2.0 Async, Alembic |
| **Database & Search** | PostgreSQL 18 + pgvector 0.8.6 |
| **Object Storage** | S3 API (AWS S3 prod / MinIO local) |
| **LLM & Embeddings** | OpenAI Responses API (`gpt-5.6-turbo` / `text-embedding-3-small`) |
| **Media Extraction** | yt-dlp 2026.7.4 |
| **MCP Standard** | Model Context Protocol (MCP 2026-07-28 Python SDK v2) |
| **Operator Console** | Next.js 16, React 19, Tailwind CSS |
| **Linter & Formatter** | Ruff |
| **Testing** | pytest, pytest-asyncio, pytest-cov |

---

## Commands & Developer Workflows

### 1. Environment & Dependencies

```bash
# Bootstrap Python virtual environment and dependencies
uv sync

# Bootstrap Node.js dependencies for the web console
pnpm install
```

### 2. Infrastructure & Database Migrations

```bash
# Start PostgreSQL (with pgvector) and MinIO storage
docker compose -f infra/compose/docker-compose.yml up -d

# Run database migrations
./infra/scripts/run-migrations.sh

# Verify stack health
./infra/scripts/healthcheck.sh
```

### 3. Running Services Locally

```bash
# Control API (Port 8000)
uv run uvicorn aegis_api.main:app --host 0.0.0.0 --port 8000 --reload

# Worker & Reconciler Daemon
uv run python -m aegis_worker.main

# Read-Only MCP Server (Port 8001 / stdio)
uv run python -m aegis_mcp.server

# Operator Web Console (Port 3000)
pnpm --filter aegis-web dev
```

### 4. Running the Complete 10-Stage Pipeline CLI

```bash
uv run python infra/scripts/run_playlist_pipeline.py
```

### 5. Running the Self-Growing Evaluation Loop

```bash
# Run the continuous evaluation loop
./infra/scripts/run_eval.sh

# List registered benchmark & regression cases
uv run python infra/scripts/run_eval_loop.py --list-cases

# Record a failure to expand the regression test suite
uv run python infra/scripts/run_eval_loop.py --record-failure "What is Paxos consensus?" --failure-mode RETRIEVAL_MISS
```

### 6. Quality Assurance, Testing, and Linting

```bash
# Run the full test suite (79+ tests)
uv run pytest tests/

# Run tests by category
uv run pytest tests/unit/
uv run pytest tests/integration/
uv run pytest tests/contract/
uv run pytest tests/recovery/
uv run pytest tests/evaluation/

# Run Ruff linter and formatter
uv run ruff check .
uv run ruff format --check .
```

---

## Acceptance Gates (Must Pass for All Changes)

- **Domain Isolation**: No framework dependencies added to `packages/domain`.
- **Test Integrity**: All pytest test suites must pass cleanly (`79 passed`).
- **Evaluation Loop Pass**: The self-growing evaluation loop passes with Recall@5 $\ge$ 90% and Citation Correctness $\ge$ 95%.
- **Adaptive Regression Growth**: Any newly identified retrieval, extraction, or human review failure is captured in `EvalRegistry` and must not regress.
- **Linter Cleanliness**: Zero errors from `uv run ruff check .`.
- **Crash Recovery**: Crash injection tests verify no state corruption or orphan locks.
- **Idempotency**: Duplicate stage executions return cached results without duplicate billing or state duplication.
- **Evidence Binding**: Every generated knowledge item contains valid evidence IDs linked to raw transcript timestamps.
- **MCP Tool Contract**: All 5 MCP tools adhere strictly to the read-only MCP 2026-07-28 protocol specification.

---

## Antigravity Skill & MCP Integration

Aegis is equipped with a dedicated Antigravity skill located at [`.agents/skills/aegis/SKILL.md`](file:///.agents/skills/aegis/SKILL.md).
The skill provides step-by-step procedures for:
1. Ingesting and compiling video playlists.
2. Executing the self-growing evaluation loop and recording regression test cases.
3. Executing individual pipeline stages and lease reconciliations.
4. Querying compiled knowledge packages and evidence citations via MCP tools.
5. Performing database migrations, backups, and disaster recovery.