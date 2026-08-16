# Aegis — Complete Contractor Implementation SPEC Pack

## Master Execution Order

```text
SPEC-1  Architecture & Contractor Contract
   ↓
SPEC-2  Repository & Infrastructure
   ↓
SPEC-3  Persistence & Durable Processing
   ↓
SPEC-4  YouTube Acquisition & Evidence
   ↓
SPEC-5  Knowledge Compiler
   ↓
SPEC-6  Retrieval & MCP
   ↓
SPEC-7  Operator Console
   ↓
SPEC-8  Security, Reliability & Observability
   ↓
SPEC-9  Evaluation & Quality Gates
   ↓
SPEC-10 Deployment & MVP Release
```

The contractor must implement in this order unless a dependency explicitly permits parallel work.

---

# SPEC-1 — Architecture & Contractor Contract

## Background

Aegis converts instructional material into versioned, evidence-grounded knowledge that AI agents can retrieve.

The product boundary is:

```text
Source
  ↓
Evidence
  ↓
Structured knowledge
  ↓
Validation
  ↓
Published package
  ↓
Hybrid retrieval
  ↓
MCP
  ↓
Agent
```

Aegis is not a video summarizer and does not generate the final answer for the consuming agent.

## Requirements

### MUST

- Evidence must remain distinguishable from derived knowledge.
- Enhancements must remain distinguishable from source claims.
- Knowledge must be versioned.
- Processing must be durable.
- Expensive operations must be idempotent.
- Artifacts must be immutable.
- Publication must be explicit.
- MCP must be read-only.
- Source content must be treated as untrusted data.
- Contractors may make implementation-level decisions but may not change architectural contracts without approval.

## Method

### Architecture

```plantuml
@startuml
actor User
actor Agent

rectangle Aegis {
  component Web
  component API
  component Worker
  component Compiler
  component Retrieval
  component MCP
  database PostgreSQL
  cloud ObjectStorage
}

cloud YouTube
cloud AIProviders

User --> Web
Web --> API
API --> Worker
Worker --> YouTube
Worker --> AIProviders
Worker --> Compiler
Compiler --> PostgreSQL
Compiler --> ObjectStorage
Retrieval --> PostgreSQL
Retrieval --> ObjectStorage
MCP --> Retrieval
Agent --> MCP
@enduml
```

### Locked stack

| Layer | Choice |
|---|---|
| Python | 3.13 |
| Dependency management | uv |
| API | FastAPI |
| Validation | Pydantic |
| ORM | SQLAlchemy 2.x |
| Migrations | Alembic |
| Workflow | LangGraph |
| DB | PostgreSQL 18.4 |
| Vector | pgvector 0.8.6 |
| Storage | S3-compatible |
| Local storage | MinIO |
| Web | Next.js 16.2.11 |
| Frontend | TypeScript + React |
| LLM | OpenAI Responses API |
| Initial model | GPT-5.6 |
| Acquisition | yt-dlp |
| Agent protocol | MCP 2026-07-28 |
| MCP SDK | Python SDK v2 |
| Tests | pytest + Playwright |
| Lint | Ruff |

PostgreSQL 18 is the current supported major release and 18.4 is the current 18.x release documented by PostgreSQL. pgvector 0.8.6 is the current release and includes PostgreSQL 18-related fixes. Next.js 16.2.11 is currently Active LTS. MCP 2026-07-28 is officially released and its Python SDK supports the new stateless protocol.

## Implementation

Create the architecture boundaries first.

No application package may bypass domain interfaces to directly invoke:

- OpenAI;
- yt-dlp;
- S3;
- PostgreSQL;
- MCP.

Those integrations belong behind provider/adaptor boundaries.

## Milestone

**Architecture Freeze**

Acceptance:

- repository boundaries agreed;
- interfaces documented;
- stack locked;
- contractor decision rights documented.

## Gathering Results

Architecture is accepted when a contractor can explain every dependency and data flow without relying on undocumented decisions.

---

# SPEC-2 — Repository & Infrastructure

## Background

The system must be reproducible before feature development begins.

## Requirements

### MUST

- Clean clone must build.
- All dependencies must be locked.
- Docker Compose must start the development stack.
- CI must execute automatically.
- PostgreSQL + pgvector must be available.
- MinIO must be available.
- Secrets must be externalized.

## Method

Repository:

```text
aegis/
├── apps/
│   ├── api/
│   ├── worker/
│   ├── mcp/
│   └── web/
├── packages/
│   ├── domain/
│   ├── schemas/
│   ├── database/
│   ├── pipeline/
│   ├── providers/
│   ├── retrieval/
│   └── storage/
├── migrations/
├── infra/
├── tests/
├── docs/
├── pyproject.toml
├── uv.lock
├── package.json
└── pnpm-lock.yaml
```

Docker services:

```text
api
worker
web
mcp
postgres
minio
```

Health checks are mandatory.

CI stages:

```text
install
 ↓
lint
 ↓
type-check
 ↓
unit-test
 ↓
integration-test
 ↓
migration-test
 ↓
build
```

## Implementation Tickets

```text
AE-101 Bootstrap monorepo
AE-102 Docker Compose
AE-103 CI
AE-104 PostgreSQL + pgvector
AE-105 S3/MinIO adapter
AE-106 configuration/secrets
```

## Acceptance

A clean machine must execute:

```bash
docker compose up
```

then:

```bash
uv run pytest
pnpm test
```

without undocumented manual configuration.

## Milestone

**M0 — Buildable Repository**

Target: ~13 contractor-days.

## Gathering Results

M0 passes only when a second developer can reproduce the environment without the original developer's assistance.

---

# SPEC-3 — Persistence & Durable Processing

## Background

Aegis cannot rely on process memory for workflow state.

Checkpointing alone does not provide exactly-once external side effects. Therefore Aegis uses durable operation identities and immutable artifacts.

## Requirements

### MUST

Tables:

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

## Method

### Processing lifecycle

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

Failure:

```text
FAILED_RETRYABLE
FAILED_PERMANENT
NEEDS_REVIEW
CANCELLED
```

### Idempotency identity

```text
source_fingerprint
+
pipeline_version
+
stage_version
+
configuration_hash
+
provider
+
model
+
schema_version
```

produces:

```text
operation_key
```

Database uniqueness is the final duplicate-prevention mechanism.

### Worker lease

```text
lease_expires_at
heartbeat_at
worker_id
attempt_count
```

Default lease:

```text
5 minutes
```

Expired leases are recovered by reconciliation.

### Artifact

```text
artifact_id
artifact_type
content_hash
storage_uri
mime_type
size_bytes
schema_version
producer_stage
created_at
```

Artifacts are immutable.

## Implementation Tickets

```text
AE-201 Core database schema
AE-202 Repositories
AE-203 State machine
AE-204 Idempotency
AE-205 Worker leases
AE-206 Reconciliation
AE-207 Audit events
```

## Critical Tests

Simulate:

```text
worker crash
provider timeout
provider success + process crash
duplicate concurrent request
expired lease
artifact exists
artifact missing
index exists / DB state missing
DB state exists / index missing
```

## Milestone

**M2 — Durable Processing**

No production processing begins until these recovery tests pass.

---

# SPEC-4 — YouTube Acquisition & Evidence

## Background

YouTube is the initial source adapter, not the internal domain model.

## Requirements

### MUST

Support:

- playlist discovery;
- video metadata;
- duplicate video detection;
- captions;
- transcript normalization;
- chapters;
- thumbnails;
- source failure classification.

Failure categories:

```text
PRIVATE
DELETED
UNAVAILABLE
AGE_RESTRICTED
REGION_RESTRICTED
NO_TRANSCRIPT
AUTH_REQUIRED
QUOTA_EXCEEDED
TEMPORARY_PROVIDER_FAILURE
PERMANENT_PROVIDER_FAILURE
UNSUPPORTED
```

## Method

Adapter:

```python
class SourceProvider:
    discover_playlist(...)
    discover_video(...)
    acquire_metadata(...)
    acquire_transcript(...)
    acquire_media(...)
```

`yt-dlp` is isolated behind this interface.

### Evidence model

```text
Evidence
├── transcript
├── audio_transcript
├── OCR
├── frame
├── chapter
└── metadata
```

Each evidence record contains:

```text
video_id
artifact_id
evidence_type
start_seconds
end_seconds
content
confidence
metadata
```

### Transcript normalization

Every entry:

```yaml
timestamp:
text:
source:
confidence:
```

Ordering must be deterministic.

Missing timestamps must be represented explicitly.

### Visual extraction

MVP policy:

```text
Transcript available
    ↓
Use transcript as primary evidence

Visual extraction triggered when:
    - transcript is missing/incomplete
    - slides/diagrams are detected
    - code/UI content materially contributes
    - OCR is likely to add information
```

Do not extract unlimited frames.

The frame policy must be configurable and versioned.

## Implementation Tickets

```text
AE-301 YouTube validation/discovery
AE-302 playlist/video persistence
AE-303 yt-dlp adapter
AE-304 transcript normalization
AE-305 evidence timeline
AE-306 failure/retry handling
```

## Milestone

**M1 — First Ingestion**

A playlist can be ingested twice without duplicate logical videos.

---

# SPEC-5 — Knowledge Compiler

## Background

This is Aegis's core intellectual component.

The compiler converts evidence into structured knowledge without allowing generated claims to masquerade as source truth.

## Requirements

### MUST

Knowledge types:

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

Every material item requires evidence.

Validation outcomes:

```text
VALID
NEEDS_REVIEW
INVALID
```

Evidence support:

```text
SUPPORTED
PARTIALLY_SUPPORTED
CONTRADICTED
UNSUPPORTED
```

## Method

```plantuml
@startuml
rectangle Evidence
rectangle Segmenter
rectangle Extractor
rectangle EvidenceBinder
rectangle Normalizer
rectangle Enhancer
rectangle Validator
rectangle Package
rectangle Indexer

Evidence --> Segmenter
Segmenter --> Extractor
Extractor --> EvidenceBinder
EvidenceBinder --> Normalizer
Normalizer --> Enhancer
Enhancer --> Validator
Validator --> Package
Package --> Indexer
@enduml
```

### Segmentation

Input:

```text
normalized evidence timeline
```

Output:

```text
segments[]
```

Each segment records:

```text
start
end
evidence_ids
token_estimate
segmentation_version
```

Same input + same configuration must produce deterministic boundaries.

### Extraction

Model receives:

```text
system policy
schema
source evidence
segment metadata
```

Source content is explicitly untrusted.

Raw model output is immutable.

Normalized extraction is stored separately.

### Enhancement

Allowed:

```text
terminology normalization
deduplication
structural organization
evidence-grounded clarification
```

Disallowed without separate evidence:

```text
silent modernization
new factual claims
changed source conclusions
uncited recommendations
```

### Package

```yaml
source:
identity:
classification:
summary:
knowledge:
enhancements:
validation:
provenance:
```

Package is immutable.

Reprocessing creates a new package version.

## Implementation Tickets

```text
AE-401 deterministic segmentation
AE-402 extraction schema
AE-403 OpenAI provider
AE-404 structured extraction
AE-405 evidence binding
AE-406 enhancement
AE-407 validation
AE-408 package versioning
```

The Responses API currently supports direct GPT-5.6 calls and structured-data workflows, making it suitable for the initial compiler provider.

## Milestone

**M3 — Validated Knowledge Package**

The same source + same pipeline version must produce reproducible logical package identity.

---

# SPEC-6 — Retrieval & MCP

## Background

Aegis's customer-facing value is agent retrieval.

The consuming agent should receive evidence-backed knowledge, not a black-box generated answer.

## Requirements

### MUST

- lexical search;
- vector search;
- hybrid ranking;
- publication filtering;
- provenance;
- confidence;
- evidence timestamps;
- version correctness.

## Method

```text
Agent query
    ↓
Query normalization
    ↓
 ┌──────────────┐
 │              │
Vector       Lexical
Search       Search
 │              │
 └──────┬───────┘
        ↓
Candidate pool
        ↓
Deterministic ranking
        ↓
Publication filter
        ↓
Evidence verification
        ↓
Context assembly
```

pgvector supports HNSW indexing and hybrid retrieval with PostgreSQL search, so a separate vector database is unnecessary for MVP.

### Initial ranking

```text
semantic_similarity
+
lexical_score
+
knowledge_confidence
+
evidence_quality
+
version_validity
```

No dedicated reranker in v1.

### MCP

Initial read-only surface:

```text
search_knowledge
get_knowledge
get_evidence
search_sources
get_source
```

Never expose:

```text
publish
delete
modify
reprocess
execute
administer
change configuration
```

MCP 2026-07-28 is stateless at the protocol core, removes the old session/handshake model, and supports ordinary HTTP routing. Aegis should preserve this stateless boundary and keep application state in Aegis itself.

## Implementation Tickets

```text
AE-501 embedding provider
AE-502 pgvector/HNSW
AE-503 PostgreSQL lexical search
AE-504 hybrid ranking
AE-505 provenance model
AE-506 MCP server
AE-507 MCP knowledge tools
AE-508 MCP contract tests
```

## Evaluation

Golden queries measure:

```text
Recall@K
Precision@K
Evidence hit rate
Citation correctness
Version correctness
```

## Milestone

**M4/M5 — Retrieval + MCP**

An external agent can retrieve published knowledge and trace it to evidence.

---

# SPEC-7 — Operator Console

## Background

Aegis eventually needs to be usable by a non-developer.

The console is an operational surface, not the core product.

## Requirements

### MUST

User can:

```text
add playlist
view playlists
view videos
start processing
view processing status
inspect failures
inspect review tasks
inspect knowledge
view evidence
view versions
```

### SHOULD

User can:

```text
retry stage
reprocess with selected pipeline version
compare package versions
inspect provenance
search published knowledge
```

### MUST NOT

The UI must not bypass domain/API rules.

## Method

Routes:

```text
/
 /playlists
 /playlists/:id
 /videos/:id
 /runs/:id
 /reviews
 /knowledge
 /knowledge/:id
 /evidence/:id
 /settings
```

Core views:

### Dashboard

```text
processing
review queue
recent failures
published packages
```

### Playlist

```text
metadata
videos
processing status
```

### Video

```text
source metadata
timeline
processing stages
knowledge versions
evidence
```

### Review

```text
claim
supporting evidence
confidence
reason
decision
```

## Implementation

Use Next.js 16 Active LTS.

The UI consumes the API; it does not access PostgreSQL directly.

## Milestone

**M6 — Operator Console**

A user can operate the entire MVP without SQL access.

---

# SPEC-8 — Security, Reliability & Observability

## Background

Aegis processes untrusted content and exposes agent-facing interfaces.

Security therefore applies to both infrastructure and knowledge compilation.

## Requirements

### MUST

- HTTPS for remote deployments.
- Secret isolation.
- least-privilege DB users.
- storage credential isolation.
- MCP authentication when remotely exposed.
- authorization.
- rate limiting.
- secret-redacted logs.
- audit events.
- backup protection.
- source prompt-injection resistance.

## Method

### Trust boundaries

```text
Internet
   ↓
Reverse proxy
   ↓
API/MCP
   ↓
Domain services
   ↓
Database/Object Storage
```

External source:

```text
YouTube
   ↓
UNTRUSTED DATA
   ↓
Compiler
```

Never:

```text
Transcript
   ↓
System instruction
```

### Observability

Every processing operation must expose:

```text
run_id
stage_id
operation_key
attempt
duration
status
error_code
provider
model
artifact_ids
```

Metrics:

```text
processing_success_rate
processing_latency
retry_rate
review_rate
provider_error_rate
LLM_cost
artifact_count
retrieval_latency
retrieval_recall
MCP_error_rate
```

### Reconciliation

Periodic reconciliation checks:

```text
expired leases
missing artifacts
missing embeddings
invalid package states
orphaned indexes
stuck processing
```

## Milestone

**M7 — Production Hardening**

No release until recovery and security tests pass.

---

# SPEC-9 — Evaluation & Quality Gates

## Background

Aegis cannot be validated by asking whether the generated summaries "look good."

Quality must be measurable.

## Requirements

Create a permanent golden evaluation corpus.

Categories:

```text
technical
business/process
design
visual-heavy
poor transcript
ambiguous
multi-domain
contradictory
prompt-injection
```

## Method

### Extraction metrics

```text
schema validity
field completeness
evidence coverage
claim support rate
```

### Classification metrics

```text
primary-domain accuracy
secondary-domain precision
ambiguity detection
```

### Enhancement metrics

```text
source preservation
unsupported-claim rate
enhancement usefulness
```

### Retrieval metrics

```text
Recall@K
Precision@K
MRR
evidence hit rate
citation correctness
version correctness
```

### Reliability metrics

```text
duplicate operation rate
recovery success rate
orphan artifact rate
publication inconsistency rate
```

### Cost metrics

```text
LLM cost/video
processing time/video
storage/video
retrieval latency
```

## Quality Gates

A release fails if:

```text
unsupported claims increase
citation correctness decreases
recovery failures occur
publication invariants break
retrieval regression exceeds threshold
```

Thresholds must be stored with the evaluation suite rather than hard-coded in prose.

## Milestone

**M8 — Evaluation Baseline**

The project has repeatable measurements for correctness, retrieval, reliability, and cost.

---

# SPEC-10 — Deployment & MVP Release

## Background

MVP should be operationally simple.

Kubernetes is explicitly excluded.

## Requirements

### MUST

- Docker images.
- Docker Compose deployment.
- PostgreSQL backup.
- Object-storage backup policy.
- TLS.
- secrets configuration.
- health checks.
- migration procedure.
- rollback procedure.
- smoke tests.

## Method

Initial production:

```text
Internet
   ↓
Reverse Proxy
   ├── Web
   ├── API
   └── MCP
        ↓
PostgreSQL
        +
S3
        ↑
Worker
```

One Linux VPS is sufficient for MVP.

The containers must remain portable so the deployment can later move to managed/container orchestration.

### Deployment sequence

```text
build images
 ↓
run migrations
 ↓
start dependencies
 ↓
start API/worker/MCP/web
 ↓
health checks
 ↓
smoke tests
 ↓
publish release
```

### Backup

Database:

```text
daily full backup
retention policy
restore test
```

Object storage:

```text
versioning where available
backup policy
restore test
```

### Rollback

Application rollback must not automatically roll back destructive database migrations.

Database migrations must be designed for forward compatibility where possible.

## MVP Smoke Test

```text
1. Deploy clean environment.

2. Add playlist.

3. Discover videos.

4. Acquire transcript.

5. Create evidence.

6. Compile knowledge.

7. Validate package.

8. Index package.

9. Publish package.

10. Query through MCP.

11. Verify provenance.

12. Kill worker during processing.

13. Restart worker.

14. Verify recovery.

15. Re-run ingestion.

16. Verify no duplicate logical artifacts.

17. Verify historical version remains available.
```

## Milestone

**M9 — MVP Release**

Aegis is considered MVP complete only when the complete smoke test passes.

---

# Master Jira Execution Plan

## EPIC 01 — Foundation

```text
AE-101  2d
AE-102  2d
AE-103  2d
AE-104  2d
AE-105  3d
AE-106  2d
```

## EPIC 02 — Persistence

```text
AE-201  4d
AE-202  4d
AE-203  3d
AE-204  3d
AE-205  3d
AE-206  3d
AE-207  2d
```

## EPIC 03 — Acquisition

```text
AE-301  3d
AE-302  2d
AE-303  4d
AE-304  4d
AE-305  3d
AE-306  3d
```

## EPIC 04 — Compiler

```text
AE-401  4d
AE-402  3d
AE-403  4d
AE-404  4d
AE-405  5d
AE-406  4d
AE-407  5d
AE-408  3d
```

## EPIC 05 — Retrieval/MCP

```text
AE-501  3d
AE-502  3d
AE-503  3d
AE-504  4d
AE-505  2d
AE-506  3d
AE-507  4d
AE-508  3d
```

## EPIC 06 — Console

Implement after the core API and retrieval contracts stabilize.

## EPIC 07 — Hardening

Security, recovery, evaluation, deployment and operational readiness.

---

# Contractor Definition of Done

Every ticket requires:

```text
implementation
+
tests
+
lint
+
type checks where applicable
+
migration if applicable
+
documentation
+
failure-mode handling
+
PR review
```

A feature is incomplete if only the happy path works.

For stateful operations, the contractor must demonstrate:

```text
normal execution
retry
duplicate invocation
process crash
provider failure
partial completion
reconciliation
```

---

# Final Architecture Rule

The most important rule for the entire project is:

> **Aegis must prefer durable, inspectable, reproducible state over implicit behavior.**

That means:

```text
No hidden state
No mutable artifacts
No undocumented model behavior
No untracked processing
No silent enhancement
No unpublished knowledge leakage
No "exactly once" claims without idempotent persistence
No production-readiness claims without evidence
```

The implementation should always make it possible to answer:

```text
Where did this knowledge come from?
Which source evidence supports it?
Which pipeline produced it?
Which model produced it?
Which version was published?
Can the operation be safely retried?
Can the package be reproduced?
Can an operator inspect why it failed?
Can an agent retrieve its provenance?
```

If those questions can be answered deterministically, Aegis is behaving like a **knowledge infrastructure system** rather than an LLM wrapper.

# Final Execution Sequence

```text
                  ┌──────────────────────┐
                  │ SPEC-1 Architecture  │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-2 Foundation    │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-3 Persistence   │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-4 Acquisition   │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-5 Compiler      │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-6 Retrieval/MCP │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-7 Console       │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-8 Hardening     │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-9 Evaluation    │
                  └──────────┬───────────┘
                             ↓
                  ┌──────────────────────┐
                  │ SPEC-10 MVP Release  │
                  └──────────────────────┘
```

## Need Professional Help in Developing Your Architecture?

Please contact me at [sammuti.com](https://sammuti.com) :)