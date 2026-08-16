# SPEC-1-Aegis — Contractor-Ready MVP Build Plan

## Background

Aegis converts instructional material into **evidence-grounded, versioned knowledge that AI agents can retrieve**.

The product is not a YouTube summarizer.

The core transformation is:

```text
Instructional source
      ↓
Evidence extraction
      ↓
Structured knowledge
      ↓
Evidence validation
      ↓
Versioned knowledge package
      ↓
Hybrid retrieval
      ↓
MCP
      ↓
AI agent
```

The previous architecture established this product boundary but left several technology and implementation choices unresolved.

This specification locks those choices and defines the first implementation contract for contractors.

### Architectural correction

Aegis will distinguish three classes of information:

1. **Source evidence** — what the source actually contains.
2. **Derived knowledge** — structured information inferred from that evidence.
3. **Enhancement** — normalization or enrichment performed by Aegis.

No generated information becomes source truth merely because an LLM produced it.

Aegis also does not promise universal exactly-once execution. Instead it provides:

- durable stage state;
- deterministic operation identities;
- idempotent artifact creation;
- worker leases;
- retry/recovery;
- reconciliation;
- immutable versions.

This is the implementable guarantee.

---

## Requirements

### Must

#### Product

- **R1:** Ingest YouTube playlists.
- **R2:** Represent individual videos independently of playlists.
- **R3:** Produce structured knowledge packages.
- **R4:** Bind material knowledge claims to evidence.
- **R5:** Version all generated knowledge.
- **R6:** Expose only published knowledge to external agents.
- **R7:** Support human review for ambiguous or invalid results.
- **R8:** Preserve historical processing results.

#### Processing

- **R9:** Process each stage independently.
- **R10:** Persist every stage's status.
- **R11:** Make expensive operations idempotent.
- **R12:** Retry transient provider failures.
- **R13:** Recover abandoned jobs.
- **R14:** Detect inconsistent state through reconciliation.
- **R15:** Never mutate completed artifacts.
- **R16:** Never publish partially validated packages.

#### Retrieval

- **R17:** Support lexical retrieval.
- **R18:** Support vector retrieval.
- **R19:** Fuse both result sets.
- **R20:** Filter unpublished/invalid knowledge.
- **R21:** Return provenance with results.
- **R22:** Return evidence timestamps where available.

#### MCP

- **R23:** Implement MCP 2026-07-28.
- **R24:** Use the official Python MCP SDK v2.
- **R25:** Keep the MCP server read-only.
- **R26:** Keep MCP transport/protocol code separate from domain logic.
- **R27:** Support future MCP protocol upgrades without changing the retrieval domain model.

#### Security

- **R28:** Treat source material as untrusted data.
- **R29:** Prevent transcript/OCR/video content from becoming application instructions.
- **R30:** Keep provider credentials outside the knowledge database.
- **R31:** Apply least-privilege database/storage access.
- **R32:** Do not expose administrative operations through MCP.

### Should

- Multimodal evidence.
- OCR.
- Source screenshots/frame evidence.
- Cost tracking.
- Prompt/model version tracking.
- Golden retrieval evaluation.
- Crash-injection tests.
- Knowledge package export/import.
- Review queue.

### Could

- Additional source adapters.
- Cross-video concept graphs.
- Documentation verification.
- Knowledge graph visualization.
- Multi-user accounts.
- Cloud-native horizontal scaling.

### Won't

- SaaS billing.
- Multi-tenancy in MVP.
- Real-time livestream processing.
- Arbitrary code execution.
- Agent write access.
- Automatic source modernization.
- Separate vector database.

---

## Method

## 1. Locked Technology Stack

| Layer | Decision | Version |
|---|---|---|
| Backend | Python | 3.13 |
| Python environment | uv | lock with `uv.lock` |
| API | FastAPI | 0.139.2 |
| Validation | Pydantic | 2.13.3 |
| ORM | SQLAlchemy | 2.0.51 |
| Migrations | Alembic | 1.18.5 |
| Database | PostgreSQL | 18.4 |
| Vector search | pgvector | 0.8.6 |
| Workflow | LangGraph | 1.2.9 |
| Web console | Next.js | 16.2.11 |
| UI | React + TypeScript | version compatible with Next.js 16.2.11 |
| YouTube acquisition | yt-dlp | 2026.7.4 |
| LLM API | OpenAI Responses API | current API |
| Initial compiler model | GPT-5.6 | configured by environment |
| MCP | MCP Python SDK | v2 stable line |
| MCP protocol | Model Context Protocol | 2026-07-28 |
| Object storage | S3 API | AWS S3 production / MinIO local |
| Containers | Docker | current stable |
| Testing | pytest | locked in uv.lock |
| Frontend testing | Playwright | locked in package lock |
| Formatting/linting | Ruff | locked in uv.lock |
| Package manager frontend | pnpm | locked via Corepack |

### Version policy

Contractors must commit both:

```text
uv.lock
pnpm-lock.yaml
```

No production dependency may use an unbounded version.

Patch upgrades are permitted only through dependency-update PRs that execute the full test suite.

---

## 2. Deployment Model

MVP deliberately avoids Kubernetes.

Production deployment:

```text
                    Internet
                       │
                 HTTPS / TLS
                       │
              ┌────────▼────────┐
              │ Reverse Proxy   │
              │ Caddy / Nginx  │
              └───────┬────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
     Next.js       FastAPI       MCP Server
        │             │             │
        └─────────────┼─────────────┘
                      │
              ┌───────▼────────┐
              │ PostgreSQL 18  │
              │ + pgvector     │
              └───────┬────────┘
                      │
              ┌───────▼────────┐
              │ S3 Object Store │
              └────────────────┘

              Worker containers
                    │
                    ├── LangGraph
                    ├── yt-dlp
                    ├── LLM APIs
                    └── media/OCR processing
```

The MVP can run on a single Linux VPS using Docker Compose.

The application must nevertheless be containerized so the same images can later move to ECS, Kubernetes, or another container platform.

---

## 3. Repository

```text
aegis/
├── apps/
│   ├── api/
│   ├── worker/
│   ├── mcp/
│   └── web/
│
├── packages/
│   ├── domain/
│   ├── schemas/
│   ├── database/
│   ├── pipeline/
│   ├── providers/
│   ├── retrieval/
│   └── storage/
│
├── migrations/
│
├── infra/
│   ├── docker/
│   ├── compose/
│   └── scripts/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── contract/
│   ├── recovery/
│   └── evaluation/
│
├── docs/
│   ├── architecture/
│   ├── api/
│   └── operations/
│
├── pyproject.toml
├── uv.lock
├── package.json
├── pnpm-lock.yaml
└── README.md
```

The `packages/domain` package must contain business concepts without FastAPI, LangGraph, PostgreSQL, or provider-specific imports.

This prevents infrastructure dependencies from leaking into the domain model.

---

## 4. Database

PostgreSQL is the system of record.

pgvector is installed as an extension.

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### Core tables

```text
sources
playlists
playlist_memberships
videos

processing_runs
stage_runs
artifacts
evidence

knowledge_packages
knowledge_items
knowledge_relationships
embeddings

idempotency_records
review_tasks
pipeline_versions
audit_events
```

### videos

```text
id UUID PRIMARY KEY
source_id UUID NOT NULL
external_video_id TEXT NOT NULL UNIQUE
title TEXT
url TEXT NOT NULL
published_at TIMESTAMPTZ
duration_seconds INTEGER
language TEXT
source_status TEXT NOT NULL
source_metadata JSONB NOT NULL DEFAULT '{}'
created_at TIMESTAMPTZ NOT NULL
updated_at TIMESTAMPTZ NOT NULL
```

### processing_runs

```text
id UUID PRIMARY KEY
video_id UUID NOT NULL
source_fingerprint TEXT NOT NULL
pipeline_version TEXT NOT NULL
schema_version TEXT NOT NULL
status TEXT NOT NULL
started_at TIMESTAMPTZ
completed_at TIMESTAMPTZ
error_code TEXT
error_detail JSONB
created_at TIMESTAMPTZ NOT NULL
```

Unique identity:

```text
(video_id, source_fingerprint, pipeline_version, schema_version)
```

### stage_runs

```text
id UUID PRIMARY KEY
processing_run_id UUID NOT NULL
stage_name TEXT NOT NULL
stage_version TEXT NOT NULL

status TEXT NOT NULL

attempt_count INTEGER NOT NULL DEFAULT 0
worker_id TEXT
lease_expires_at TIMESTAMPTZ
heartbeat_at TIMESTAMPTZ

input_artifact_ids JSONB NOT NULL DEFAULT '[]'
output_artifact_ids JSONB NOT NULL DEFAULT '[]'

error_code TEXT
error_detail JSONB

started_at TIMESTAMPTZ
completed_at TIMESTAMPTZ

UNIQUE (
    processing_run_id,
    stage_name,
    stage_version
)
```

### artifacts

```text
id UUID PRIMARY KEY
artifact_type TEXT NOT NULL
content_hash TEXT NOT NULL
storage_uri TEXT NOT NULL
mime_type TEXT NOT NULL
size_bytes BIGINT NOT NULL
schema_version TEXT NOT NULL
producer_stage TEXT NOT NULL
created_at TIMESTAMPTZ NOT NULL

UNIQUE (
    artifact_type,
    content_hash,
    schema_version
)
```

Artifacts are immutable.

### evidence

```text
id UUID PRIMARY KEY
video_id UUID NOT NULL
artifact_id UUID NOT NULL

evidence_type TEXT NOT NULL

start_seconds NUMERIC
end_seconds NUMERIC

content TEXT
confidence NUMERIC

metadata JSONB NOT NULL DEFAULT '{}'

created_at TIMESTAMPTZ NOT NULL
```

### knowledge_packages

```text
id UUID PRIMARY KEY

video_id UUID NOT NULL
processing_run_id UUID NOT NULL

package_version INTEGER NOT NULL

source_fingerprint TEXT NOT NULL
pipeline_version TEXT NOT NULL
schema_version TEXT NOT NULL

status TEXT NOT NULL
validation_status TEXT NOT NULL

confidence NUMERIC

published_at TIMESTAMPTZ

created_at TIMESTAMPTZ NOT NULL
```

### knowledge_items

```text
id UUID PRIMARY KEY
package_id UUID NOT NULL

item_type TEXT NOT NULL
title TEXT NOT NULL
content JSONB NOT NULL

confidence NUMERIC
validation_status TEXT NOT NULL

created_at TIMESTAMPTZ NOT NULL
```

### embeddings

```text
id UUID PRIMARY KEY
knowledge_item_id UUID NOT NULL

embedding_model TEXT NOT NULL
embedding_version TEXT NOT NULL

embedding vector(N)
search_text TSVECTOR

created_at TIMESTAMPTZ NOT NULL

UNIQUE (
    knowledge_item_id,
    embedding_model,
    embedding_version
)
```

`N` must be selected from the actual production embedding model and must never be hard-coded into application logic.

---

## 5. Processing State Machine

```text
DISCOVERED
    ↓
ACQUIRED
    ↓
EXTRACTED
    ↓
SEGMENTED
    ↓
STRUCTURED
    ↓
EVIDENCE_BOUND
    ↓
ENHANCED
    ↓
VALIDATED
    ↓
INDEXED
    ↓
PUBLISHED
```

Failure states:

```text
FAILED_RETRYABLE
FAILED_PERMANENT
NEEDS_REVIEW
CANCELLED
```

A failed stage must not mutate the previous successful artifact.

---

## 6. Pipeline Stages

### Stage 1 — Discover

Input:

```text
playlist URL
```

Output:

```text
playlist
playlist_memberships
video metadata
```

No LLM is used.

### Stage 2 — Acquire

Use yt-dlp.

Acquire, where available:

- video metadata;
- captions/transcript;
- media stream information;
- thumbnail;
- chapter information.

Raw/large artifacts go to S3.

Database stores metadata and artifact references.

### Stage 3 — Evidence Extraction

Create a normalized timeline:

```text
timestamp
source type
content
confidence
artifact reference
```

Supported evidence types:

```text
TRANSCRIPT
AUDIO_TRANSCRIPT
OCR
FRAME
CHAPTER
METADATA
```

### Stage 4 — Segmentation

Split material into semantic windows.

Each segment must have:

```text
segment_id
start_time
end_time
text
evidence_ids
token_estimate
```

The segmenter must be deterministic for the same input and configuration.

### Stage 5 — Structured Extraction

Use the OpenAI Responses API with a strict JSON schema.

The model must return typed objects such as:

```text
Concept
Fact
Procedure
Rule
Example
Prerequisite
Outcome
Relationship
```

The raw model response is stored as an artifact.

It is never treated as published knowledge.

### Stage 6 — Evidence Binding

For each candidate:

```text
SUPPORTED
PARTIALLY_SUPPORTED
CONTRADICTED
UNSUPPORTED
```

Every `SUPPORTED` claim requires one or more evidence references.

`UNSUPPORTED` candidates cannot enter publication.

### Stage 7 — Enhancement

Allowed in MVP:

```text
normalization
deduplication
structural organization
terminology normalization
evidence-grounded clarification
```

Not allowed:

```text
inventing missing information
silently modernizing recommendations
changing source conclusions
adding uncited factual claims
```

### Stage 8 — Validation

Run:

1. JSON/schema validation.
2. Referential validation.
3. Evidence coverage validation.
4. Confidence threshold validation.
5. Contradiction checks.
6. Source-grounding checks.

Result:

```text
VALID
NEEDS_REVIEW
INVALID
```

### Stage 9 — Indexing

Only `VALID` packages are indexed.

Build:

```text
TSVECTOR
vector embedding
metadata filters
```

### Stage 10 — Publication

Publication is an atomic database transition.

The package becomes visible to retrieval only after:

```text
package VALID
AND
all required artifacts exist
AND
embeddings exist
AND
lexical index exists
```

---

## 7. Idempotency

Every expensive stage receives:

```text
operation_key =
SHA256(
    source_identity
    + stage_name
    + stage_version
    + relevant_configuration
    + provider
    + model
)
```

Before execution:

```text
lookup operation_key
```

If successful:

```text
return existing artifact
```

If active:

```text
do not execute concurrently
```

If expired:

```text
acquire new lease
```

If failed retryably:

```text
increment attempt
retry with backoff
```

The system must use database uniqueness constraints as the final duplicate-prevention mechanism.

Application-level checks alone are insufficient.

---

## 8. Worker Recovery

Worker lease:

```text
RUNNING
    ↓
heartbeat every 15 seconds
    ↓
lease expires
    ↓
reconciliation detects abandoned stage
    ↓
stage returns to retryable state
```

Default lease:

```text
5 minutes
```

A stage processing longer than five minutes must extend its lease.

Workers must never rely solely on in-memory state.

---

## 9. LangGraph Boundary

LangGraph is responsible for:

- orchestration;
- stage transitions;
- durable workflow state;
- checkpointing;
- recovery.

Aegis owns:

- database state;
- artifact identity;
- idempotency;
- publication;
- provider abstraction;
- business validation.

LangGraph must not become the source of truth for processing state.

The database remains authoritative.

---

## 10. Provider Interfaces

All external AI/media services use interfaces.

```python
class TranscriptionProvider(Protocol):
    async def transcribe(...) -> TranscriptArtifact: ...

class VisionProvider(Protocol):
    async def analyze(...) -> VisionArtifact: ...

class KnowledgeExtractor(Protocol):
    async def extract(...) -> ExtractionArtifact: ...

class EmbeddingProvider(Protocol):
    async def embed(...) -> EmbeddingArtifact: ...
```

Initial implementation:

```text
OpenAIKnowledgeExtractor
OpenAIEmbeddingProvider
YtDlpSourceProvider
```

This permits future provider substitution without rewriting the pipeline.

---

## 11. Retrieval

Candidate generation:

```text
query
 ├── PostgreSQL full-text search
 └── pgvector HNSW search
          ↓
      candidate union
          ↓
      score fusion
          ↓
   evidence filtering
          ↓
      ranking
          ↓
      response
```

Initial scoring:

```text
score =
    0.45 * semantic_score
  + 0.25 * lexical_score
  + 0.15 * knowledge_confidence
  + 0.10 * evidence_quality
  + 0.05 * version_relevance
```

These weights are configuration, not source code constants.

They must be recorded in `pipeline_versions`.

Do not introduce a neural reranker in MVP.

Add one only if the evaluation dataset demonstrates a measurable retrieval ceiling that deterministic fusion cannot overcome.

---

## 12. MCP

Aegis exposes:

```text
search_knowledge
get_knowledge
get_evidence
search_sources
get_source
```

All are read-only.

The MCP adapter communicates with the retrieval/application layer:

```text
MCP request
    ↓
MCP adapter
    ↓
Retrieval service
    ↓
Domain objects
    ↓
MCP response
```

The domain layer must have no MCP imports.

The server targets:

```text
MCP specification: 2026-07-28
Python SDK: v2 stable
Transport: Streamable HTTP
```

MCP's 2026-07-28 protocol is stateless, so Aegis does not build its own session-store dependency into the MCP layer.

The MCP SDK must be pinned in `uv.lock`.

---

## 13. MCP Response

Example:

```json
{
  "query": "How does dependency injection work?",
  "results": [
    {
      "knowledge_id": "uuid",
      "type": "procedure",
      "title": "Configure dependency injection",
      "content": {},
      "confidence": 0.94,
      "evidence": [
        {
          "evidence_id": "uuid",
          "video_id": "abc123",
          "start_seconds": 763,
          "end_seconds": 801
        }
      ]
    }
  ]
}
```

The consuming agent is responsible for turning this into natural language.

Aegis does not generate the final answer.

---

## 14. Web Console

Screens:

```text
Dashboard
Playlists
Playlist Detail
Video Processing
Review Queue
Knowledge Explorer
Knowledge Detail
Evidence Viewer
Pipeline Runs
Settings
```

### Playlist workflow

```text
Paste URL
    ↓
Validate URL
    ↓
Discover playlist
    ↓
Show videos
    ↓
Start processing
    ↓
Show per-video state
```

### Knowledge workflow

```text
Knowledge item
    ↓
Source claim
    ↓
Evidence
    ↓
Timestamp
    ↓
Processing version
```

The operator must be able to answer:

> “Why does Aegis believe this?”

without querying the database.

---

## 15. Authentication

MVP uses:

```text
single operator account
HTTP-only secure session cookie
Argon2 password hashing
```

No OAuth dependency is required for the first release.

MCP authentication is handled independently from operator authentication.

If remote MCP access is required, use the MCP specification's OAuth/OIDC-compatible authorization model rather than inventing a custom MCP authentication protocol.

---

## 16. Object Storage

Production:

```text
AWS S3
```

Development:

```text
MinIO
```

Artifacts are addressed by content hash:

```text
artifacts/
    sha256/
        ab/
            abcd1234...
```

This gives deterministic deduplication and immutable storage.

The database stores the logical artifact record and S3 URI.

---

## 17. Observability

Every processing stage emits structured logs containing:

```text
request_id
processing_run_id
stage_run_id
video_id
operation_key
pipeline_version
provider
model
duration_ms
status
error_code
```

Never log:

```text
API keys
cookies
authorization headers
private credentials
raw OAuth tokens
```

Metrics:

```text
stage_duration
stage_failure_count
stage_retry_count
provider_latency
provider_cost
queue_depth
review_count
publication_count
retrieval_latency
retrieval_recall
```

---

## Implementation

## Phase 0 — Repository Bootstrap

Contractor creates:

- monorepo;
- uv workspace;
- pnpm workspace;
- Docker Compose;
- CI;
- pre-commit checks;
- development environment;
- `.env.example`;
- README.

### Acceptance

A new contractor can clone the repository and run:

```text
docker compose up
```

and obtain:

```text
web
api
worker
mcp
postgres
minio
```

without manually installing Python dependencies.

---

## Phase 1 — Persistence

Implement:

- SQLAlchemy models;
- Alembic migrations;
- PostgreSQL;
- pgvector;
- repositories;
- artifact store;
- idempotency store.

### Acceptance

Integration tests create a complete processing run and survive application restart without state loss.

---

## Phase 2 — YouTube Vertical Slice

Implement:

```text
playlist URL
 ↓
video discovery
 ↓
metadata
 ↓
transcript
 ↓
evidence
```

No LLM yet.

### Acceptance

One real public playlist produces persisted source/video/evidence records.

---

## Phase 3 — Knowledge Compiler

Implement:

```text
segment
 ↓
extract
 ↓
bind evidence
 ↓
validate
 ↓
package
```

### Acceptance

One video produces:

```text
knowledge_package
knowledge_items
evidence links
pipeline version
model version
source fingerprint
```

---

## Phase 4 — Retrieval

Implement:

```text
embedding
TSVECTOR
HNSW
hybrid search
ranking
```

### Acceptance

Golden queries retrieve expected knowledge and evidence.

---

## Phase 5 — MCP

Implement the five MCP operations.

### Acceptance

An independent MCP client can:

```text
connect
search
retrieve
inspect evidence
```

without accessing Aegis's internal APIs.

---

## Phase 6 — Operator Console

Implement the complete processing/review/exploration workflow.

### Acceptance

A non-developer can operate Aegis without SQL or CLI access.

---

## Phase 7 — Reliability Hardening

Inject:

```text
worker crash
database restart
provider timeout
provider 500
malformed model output
duplicate worker
expired lease
missing artifact
missing embedding
```

### Acceptance

No test causes silent corruption or publication of invalid knowledge.

---

## Phase 8 — Production Release

Deliver:

```text
Docker images
Compose deployment
database migrations
backup procedure
restore procedure
environment documentation
operator documentation
contractor handoff
evaluation report
```

---

## Milestones

### M0 — Buildable Repository

**Definition of done:**

A fresh contractor can clone, bootstrap, run tests, and start the local system.

### M1 — Source Ingestion

**Definition of done:**

Playlist → videos → transcript/evidence works end-to-end.

### M2 — Knowledge Compiler

**Definition of done:**

Evidence → structured knowledge → validated package works.

### M3 — Retrieval

**Definition of done:**

Knowledge is searchable using lexical + vector retrieval.

### M4 — Agent Interface

**Definition of done:**

External MCP client can retrieve published knowledge with provenance.

### M5 — Operator Interface

**Definition of done:**

Complete ingestion/review/exploration workflow exists in the web console.

### M6 — Reliability

**Definition of done:**

Crash/retry/reconciliation test suite passes.

### M7 — MVP

**Definition of done:**

A contractor can deploy Aegis from documentation and reproduce the complete:

```text
YouTube
→ evidence
→ knowledge
→ validation
→ publication
→ retrieval
→ MCP
→ agent
```

workflow.

---

## Gathering Results

The MVP must ship with an evaluation corpus.

Each evaluation case contains:

```text
question
expected_knowledge_ids
expected_evidence_ids
acceptable_alternatives
```

### Retrieval metrics

Measure:

```text
Recall@5
Recall@10
Precision@5
Evidence Hit Rate
Citation Correctness
Version Correctness
```

### Compiler metrics

Measure:

```text
Schema Validity
Evidence Coverage
Unsupported Claim Rate
Contradiction Rate
Review Rate
```

### Reliability metrics

Measure:

```text
Crash Recovery Rate
Duplicate Operation Rate
Reconciliation Success Rate
Publication Integrity Rate
```

### Cost metrics

Measure:

```text
cost/video
cost/hour of source material
LLM tokens/video
processing duration/video
storage/video
```

### Release gates

The MVP cannot be declared complete if:

```text
unsupported claim rate is unmeasured
OR
evidence coverage is unmeasured
OR
retrieval quality is unmeasured
OR
crash recovery is untested
OR
published knowledge can reference incomplete artifacts
```

---

## Contractor Deliverables

The contractor must deliver:

- Source repository.
- Database migrations.
- Docker configuration.
- CI pipeline.
- Unit tests.
- Integration tests.
- Recovery tests.
- Retrieval evaluation suite.
- API/OpenAPI specification.
- MCP implementation.
- Operator UI.
- Infrastructure scripts.
- Backup/restore scripts.
- `.env.example`.
- Architecture documentation.
- Deployment documentation.
- Runbook.
- Dependency lockfiles.

The contractor must not deliver a system that only works through undocumented manual steps.

---

## Final Architecture Decision

The MVP architecture is locked as:

```text
                    ┌──────────────────┐
                    │   Next.js 16     │
                    │ Operator Console │
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ FastAPI 0.139     │
                    │ Control API       │
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │   LangGraph 1.2   │
                    │ Workflow Engine   │
                    └────────┬─────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
          yt-dlp          OpenAI         Media/OCR
              │              │              │
              └──────────────┼──────────────┘
                             │
                    ┌────────▼─────────┐
                    │ Immutable        │
                    │ Artifacts        │
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ PostgreSQL 18.4  │
                    │ + pgvector 0.8.6 │
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ Hybrid Retrieval │
                    └────────┬─────────┘
                             │
                    ┌────────▼─────────┐
                    │ MCP 2026-07-28   │
                    │ Python SDK v2    │
                    └────────┬─────────┘
                             │
                         AI Agents
```

### What changed from the previous design

The most important corrections are:

1. **PostgreSQL is explicitly the source of truth.** LangGraph persistence is not.
2. **Exactly-once is replaced by a precise idempotency guarantee.**
3. **Every expensive operation has a deterministic identity.**
4. **Artifacts are immutable and content-addressed.**
5. **Publication is an explicit state transition, not a side effect of indexing.**
6. **MCP is an adapter, not part of the domain model.**
7. **The MCP target is the finalized 2026-07-28 protocol.**
8. **The current MCP Python SDK v2 is used rather than designing against obsolete v1 APIs.**
9. **No separate vector database is introduced.**
10. **No Kubernetes is introduced for MVP.**
11. **The first implementation is a vertical slice, not eight partially completed subsystems.**
12. **Evaluation is part of the product, not a post-launch activity.**

The original goal was to make Aegis **agent-ready knowledge infrastructure** rather than another summarization application.

This build plan now makes that goal executable by a contractor: the stack, boundaries, persistence model, processing semantics, API surfaces, deployment model, tests, and release gates are all explicit.

## Need Professional Help in Developing Your Architecture?

Please contact me at [sammuti.com](https://sammuti.com/) :)