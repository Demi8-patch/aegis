---
title: "Software Architect GPT"
source: "https://chatgpt.com/g/g-J0FYgDhN5-software-architect-gpt/c/6a81fc7c-b7bc-83ee-a90b-817bd8122f61"
author:
published:
created: 2026-08-16
description: "Use ChatGPT to answer questions, write, create images, complete work, and code—all in one place. Get started for free or download the app."
tags:
  - "clippings"
---
Aegis\_3.md

File

**The next artifact should now be the actual Jira/GitHub-style implementation backlog**: epics → tickets → dependencies → acceptance criteria → estimated contractor effort.

## Aegis — Jira/GitHub Implementation Backlog

**Estimation basis:** contractor person-days, including implementation + unit/integration testing for the ticket. QA/review is included where stated; major cross-ticket integration is estimated separately.  
**MVP target:** ~110–130 contractor-days, assuming one senior full-stack/backend contractor with occasional frontend/DevOps support.

## Epic AE-EPIC-01 — Repository & Infrastructure Foundation

| Ticket | Title | Depends on | Effort |
| --- | --- | --- | --- |
| AE-101 | Bootstrap monorepo and dependency locking | — | 2d |
| AE-102 | Docker Compose development environment | AE-101 | 2d |
| AE-103 | CI quality/test pipeline | AE-101 | 2d |
| AE-104 | PostgreSQL + pgvector provisioning | AE-102 | 2d |
| AE-105 | S3/MinIO artifact storage adapter | AE-102 | 3d |
| AE-106 | Configuration and secrets management | AE-101 | 2d |

### AE-101 — Bootstrap monorepo and dependency locking

**Acceptance criteria**

- `apps/api`, `apps/worker`, `apps/mcp`, `apps/web` exist.
- Shared domain/schema/database/provider packages exist.
- Python dependencies are managed through `uv`.
- `uv.lock` is committed.
- Frontend dependencies are managed through `pnpm`.
- `pnpm-lock.yaml` is committed.
- No production dependency uses an unbounded version.
- `domain` contains no FastAPI, SQLAlchemy, LangGraph, or provider imports.

**Estimate:** 2d

### AE-102 — Docker Compose development environment

**Acceptance criteria**

- `docker compose up` starts API, worker, web, MCP, PostgreSQL and MinIO.
- Health checks exist for all stateful services.
- Persistent volumes preserve PostgreSQL and MinIO data.
- A clean clone can start the system without manually installing Python dependencies.

**Estimate:** 2d

### AE-103 — CI quality/test pipeline

**Acceptance criteria**

- CI runs linting, type checks, unit tests and integration tests.
- Backend and frontend lockfiles are validated.
- Migration validation runs in CI.
- Failed checks prevent merge.

**Estimate:** 2d

### AE-104 — PostgreSQL + pgvector provisioning

**Acceptance criteria**

- PostgreSQL 18.x is provisioned.
- pgvector is enabled through migration/bootstrap.
- Application connectivity is tested.
- Vector dimension is configuration-driven rather than embedded throughout application code.

**Estimate:** 2d

### AE-105 — S3/MinIO artifact storage adapter

**Acceptance criteria**

- Artifacts can be uploaded/downloaded through a provider-neutral interface.
- Content-hash addressing is implemented.
- Existing artifact with identical hash is not duplicated.
- Local development uses MinIO; production configuration supports S3.
- Storage credentials never enter application logs.

**Estimate:** 3d

### AE-106 — Configuration and secrets management

**Acceptance criteria**

- `.env.example` documents every required setting.
- Secrets are loaded only through environment/configuration providers.
- Startup fails with an actionable error when mandatory configuration is missing.
- Secrets are excluded from logs and persisted artifacts.

**Estimate:** 2d

---

## Epic AE-EPIC-02 — Persistence & Processing State

| Ticket | Title | Depends on | Effort |
| --- | --- | --- | --- |
| AE-201 | Implement core database schema | AE-104 | 4d |
| AE-202 | Implement repositories and transaction boundaries | AE-201 | 4d |
| AE-203 | Processing/stage state machine | AE-201 | 3d |
| AE-204 | Idempotency records and operation keys | AE-201 | 3d |
| AE-205 | Worker leases and heartbeats | AE-203 | 3d |
| AE-206 | Reconciliation service | AE-205 | 3d |
| AE-207 | Audit event persistence | AE-201 | 2d |

### AE-201 — Implement core database schema

**Acceptance criteria**

All specified entities exist:

- `sources`
- `playlists`
- `playlist_memberships`
- `videos`
- `processing_runs`
- `stage_runs`
- `artifacts`
- `evidence`
- `knowledge_packages`
- `knowledge_items`
- `knowledge_relationships`
- `embeddings`
- `idempotency_records`
- `review_tasks`
- `pipeline_versions`
- `audit_events`

Required foreign keys, unique constraints and indexes are implemented.

Migrations can create the database from empty state.

**Estimate:** 4d

### AE-203 — Processing/stage state machine

**Acceptance criteria**

- Only valid state transitions are accepted.
- Invalid transitions produce explicit domain errors.
- Failed stages never overwrite successful artifacts.
- Terminal processing states are immutable.
- `NEEDS_REVIEW`, retryable failure and permanent failure are distinct states.

**Estimate:** 3d

### AE-204 — Idempotency records and operation keys

**Acceptance criteria**

- Operation key follows the specification.
- Concurrent identical operations resolve to one logical operation.
- Database uniqueness is the final duplicate-prevention mechanism.
- Successful operations return their existing artifact/result.
- Retryable failures can be retried.

**Estimate:** 3d

### AE-205 — Worker leases and heartbeats

**Acceptance criteria**

- Workers acquire a database-backed lease before processing.
- Heartbeat extends the lease.
- Default lease is five minutes.
- Two workers cannot simultaneously own the same active stage.
- Expired leases are detectable without worker memory.

**Estimate:** 3d

### AE-206 — Reconciliation service

**Acceptance criteria**

The reconciler detects:

- expired worker leases;
- missing artifacts;
- missing embeddings;
- inconsistent stage state;
- processing runs stuck beyond configured thresholds.

Retryable abandoned stages are safely returned to execution.

**Estimate:** 3d

---

## Epic AE-EPIC-03 — YouTube Acquisition & Evidence

| Ticket | Title | Depends on | Effort |
| --- | --- | --- | --- |
| AE-301 | YouTube URL validation/discovery | AE-201 | 3d |
| AE-302 | Playlist/video persistence | AE-301 | 2d |
| AE-303 | yt-dlp acquisition adapter | AE-302, AE-105 | 4d |
| AE-304 | Transcript/caption normalization | AE-303 | 4d |
| AE-305 | Evidence timeline model | AE-304 | 3d |
| AE-306 | Acquisition failure/retry handling | AE-203, AE-303 | 3d |

### AE-301 — YouTube URL validation/discovery

**Acceptance criteria**

- Valid playlist URLs are accepted.
- Invalid/non-YouTube URLs are rejected.
- Playlist metadata is persisted.
- Individual videos receive stable external IDs.
- Duplicate discovery does not create duplicate videos.

**Estimate:** 3d

### AE-303 — yt-dlp acquisition adapter

**Acceptance criteria**

- Adapter is isolated behind `SourceProvider`.
- yt-dlp version is pinned.
- Metadata and available captions are acquired.
- Raw/large artifacts are stored in object storage.
- Provider failures map to Aegis retryable/permanent errors.

**Estimate:** 4d

### AE-304 — Transcript/caption normalization

**Acceptance criteria**

Every normalized transcript entry contains:

```markdown
timestamp
text
source
confidence
```
- Input caption formats are normalized into one internal schema.
- Ordering is deterministic.
- Missing timestamps are handled explicitly.
- Original transcript artifact remains immutable.

**Estimate:** 4d

### AE-305 — Evidence timeline model

**Acceptance criteria**

Evidence supports:

- transcript;
- audio transcript;
- OCR;
- frame;
- chapter;
- metadata.

Evidence can reference source artifacts and timestamp ranges.

**Estimate:** 3d

---

## Epic AE-EPIC-04 — Knowledge Compiler

| Ticket | Title | Depends on | Effort |
| --- | --- | --- | --- |
| AE-401 | Deterministic semantic segmentation | AE-305 | 4d |
| AE-402 | Knowledge extraction schema | AE-401 | 3d |
| AE-403 | OpenAI Responses provider | AE-402 | 4d |
| AE-404 | Structured extraction stage | AE-403 | 4d |
| AE-405 | Evidence binding engine | AE-404 | 5d |
| AE-406 | Enhancement/normalization stage | AE-405 | 4d |
| AE-407 | Knowledge validation engine | AE-405, AE-406 | 5d |
| AE-408 | Immutable knowledge package/versioning | AE-407 | 3d |

### AE-401 — Deterministic semantic segmentation

**Acceptance criteria**

- Same input + configuration produces identical segment boundaries.
- Every segment has start/end timestamps where source timestamps exist.
- Every segment references its evidence.
- Segment token estimates are persisted.
- Configuration/version is recorded.

**Estimate:** 4d

### AE-402 — Knowledge extraction schema

**Acceptance criteria**

Typed schemas exist for:

- Concept
- Fact
- Procedure
- Rule
- Example
- Prerequisite
- Outcome
- Relationship

Malformed objects are rejected before persistence.

**Estimate:** 3d

### AE-403 — OpenAI Responses provider

**Acceptance criteria**

- Responses API is isolated behind `KnowledgeExtractor`.
- GPT-5.6 is configurable.
- Structured output schema is enforced.
- Provider/model/version are recorded.
- Retryable API failures are classified separately from invalid model output.
- Raw model responses are stored as immutable artifacts.

**Estimate:** 4d

### AE-404 — Structured extraction stage

**Acceptance criteria**

- Segments are passed to the model with explicit source/evidence context.
- Generated candidates are persisted.
- Raw model output and normalized extraction are separately identifiable.
- Prompt/schema/model version is recorded.
- No extraction automatically becomes published knowledge.

**Estimate:** 4d

### AE-405 — Evidence binding engine

**Acceptance criteria**

Each candidate resolves to one of:

```markdown
SUPPORTED
PARTIALLY_SUPPORTED
CONTRADICTED
UNSUPPORTED
```
- `SUPPORTED` requires evidence references.
- Unsupported candidates cannot be published.
- Contradictions are retained for review rather than silently discarded.
- Evidence IDs are validated against the source video.

**Estimate:** 5d

### AE-406 — Enhancement/normalization stage

**Acceptance criteria**

Allowed transformations are implemented:

- terminology normalization;
- deduplication;
- structural organization;
- evidence-grounded clarification.

The system rejects or flags attempts to:

- introduce uncited factual claims;
- change source conclusions;
- silently modernize source recommendations.

**Estimate:** 4d

### AE-407 — Knowledge validation engine

**Acceptance criteria**

Validation checks:

- schema;
- referential integrity;
- evidence coverage;
- confidence threshold;
- contradictions;
- source grounding.

Output is exactly one of:

```markdown
VALID
NEEDS_REVIEW
INVALID
```

No invalid package reaches indexing.

**Estimate:** 5d

### AE-408 — Immutable knowledge package/versioning

**Acceptance criteria**

- Packages are immutable after creation.
- Reprocessing creates a new package version.
- Historical packages remain queryable internally.
- Package contains source fingerprint, pipeline version and schema version.
- Publication is an explicit state transition.

**Estimate:** 3d

---

## Epic AE-EPIC-05 — Retrieval & MCP

| Ticket | Title | Depends on | Effort |
| --- | --- | --- | --- |
| AE-501 | Embedding provider abstraction | AE-408 | 3d |
| AE-502 | pgvector/HNSW indexing | AE-501 | 3d |
| AE-503 | PostgreSQL lexical search | AE-408 | 3d |
| AE-504 | Hybrid retrieval/ranking | AE-502, AE-503 | 4d |
| AE-505 | Provenance-aware result model | AE-504 | 2d |
| AE-506 | MCP server foundation | AE-505 | 3d |
| AE-507 | MCP knowledge tools | AE-506 | 4d |
| AE-508 | MCP contract/integration tests | AE-507 | 3d |

### AE-501 — Embedding provider abstraction

**Acceptance criteria**

- Embedding provider is interface-based.
- Model/version are persisted per embedding.
- Embeddings are reproducible for the same configured input/model.
- Model dimension is validated at startup/migration.

**Estimate:** 3d

### AE-502 — pgvector/HNSW indexing

**Acceptance criteria**

- Valid published knowledge receives vector embeddings.
- HNSW index is created.
- Search excludes unpublished/invalid packages.
- Vector similarity query is covered by integration tests.

**Estimate:** 3d

### AE-503 — PostgreSQL lexical search

**Acceptance criteria**

- `tsvector` is generated for searchable knowledge.
- GIN index exists.
- Lexical search supports the configured language/tokenization behavior.
- Search results exclude unpublished knowledge.

**Estimate:** 3d

### AE-504 — Hybrid retrieval/ranking

**Acceptance criteria**

Ranking implements the configurable formula:

```markdown
0.45 semantic
+0.25 lexical
+0.15 confidence
+0.10 evidence quality
+0.05 version relevance
```
- Weights are configuration.
- Configuration version is recorded.
- Candidate union occurs before final ranking.
- No neural reranker is introduced.

**Estimate:** 4d

### AE-506 — MCP server foundation

**Acceptance criteria**

- MCP Python SDK v2 is used.
- MCP protocol target is 2026-07-28.
- Streamable HTTP transport works.
- MCP adapter has no domain-layer dependency.
- Authentication boundary is explicit.
- MCP has no write operations.

**Estimate:** 3d

### AE-507 — MCP knowledge tools

Implement:

```markdown
search_knowledge
get_knowledge
get_evidence
search_sources
get_source
```

**Acceptance criteria**

- Each operation has defined request/response schemas.
- Results include provenance.
- Invalid/unpublished knowledge cannot be returned.
- Evidence timestamps are returned where available.
- MCP errors do not expose internal stack traces.

**Estimate:** 4d

---

## Epic AE-EPIC-06 — Operator Console

| Ticket | Title | Depends on | Effort |
| --- | --- | --- | --- |
| AE-601 | Next.js application shell/auth | AE-101, AE-106 | 4d |
| AE-602 | Playlist management UI | AE-301 | 3d |
| AE-603 | Processing status UI | AE-203 | 4d |
| AE-604 | Review queue | AE-407 | 4d |
| AE-605 | Knowledge explorer/detail | AE-408, AE-504 | 5d |
| AE-606 | Evidence viewer | AE-305, AE-605 | 3d |
| AE-607 | Pipeline run diagnostics | AE-203 | 3d |

### AE-601 — Next.js application shell/auth

**Acceptance criteria**

- Next.js 16 application runs independently from API.
- Operator login works.
- Passwords use Argon2.
- Session uses secure HTTP-only cookies.
- Unauthenticated operators cannot access protected screens.

**Estimate:** 4d

### AE-603 — Processing status UI

**Acceptance criteria**

Operator can see:

- playlist;
- video;
- current stage;
- stage status;
- attempt count;
- failure reason;
- processing version.

No SQL/CLI access is required.

**Estimate:** 4d

### AE-604 — Review queue

**Acceptance criteria**

- `NEEDS_REVIEW` items appear automatically.
- Reviewer can inspect candidate + evidence.
- Reviewer can approve/reject according to defined workflow.
- Decision is audited.
- Rejected knowledge cannot publish.

**Estimate:** 4d

### AE-605 — Knowledge explorer/detail

**Acceptance criteria**

Operator can navigate:

```markdown
knowledge
→ source claim
→ evidence
→ timestamp
→ processing version
```

The UI exposes enough provenance to answer:

> Why does Aegis believe this?

**Estimate:** 5d

---

## Epic AE-EPIC-07 — Reliability, Security & Observability

| Ticket | Title | Depends on | Effort |
| --- | --- | --- | --- |
| AE-701 | Structured logging | AE-203 | 2d |
| AE-702 | Metrics and operational dashboard | AE-701 | 3d |
| AE-703 | Crash/retry recovery test suite | AE-205, AE-206 | 5d |
| AE-704 | Publication integrity tests | AE-407, AE-408 | 3d |
| AE-705 | Security hardening | AE-601, AE-506 | 4d |
| AE-706 | Backup/restore automation | AE-201, AE-105 | 3d |
| AE-707 | Production deployment/runbook | AE-102, AE-702 | 4d |

### AE-703 — Crash/retry recovery test suite

**Acceptance criteria**

Automated tests simulate:

- worker crash;
- database restart;
- provider timeout;
- provider 500;
- malformed model output;
- duplicate worker;
- expired lease;
- missing artifact;
- missing embedding.

The system must recover without duplicate publication or corrupted state.

**Estimate:** 5d

### AE-704 — Publication integrity tests

**Acceptance criteria**

A package cannot become `PUBLISHED` unless:

- validation passed;
- required artifacts exist;
- evidence references resolve;
- embeddings exist;
- lexical indexing exists.

Atomic publication is verified under concurrent execution.

**Estimate:** 3d

### AE-705 — Security hardening

**Acceptance criteria**

- Credentials never appear in logs.
- Raw source material is treated as untrusted data.
- Transcript/model content cannot execute application instructions.
- Administrative operations are unavailable through MCP.
- Database permissions follow least privilege.
- Security-sensitive configuration is documented.

**Estimate:** 4d

---

## Epic AE-EPIC-08 — Evaluation & Production Handoff

| Ticket | Title | Depends on | Effort |
| --- | --- | --- | --- |
| AE-801 | Evaluation corpus | AE-408 | 3d |
| AE-802 | Retrieval evaluation harness | AE-504, AE-801 | 4d |
| AE-803 | Compiler quality evaluation | AE-407, AE-801 | 4d |
| AE-804 | Cost/performance instrumentation | AE-702 | 3d |
| AE-805 | Deployment/restore validation | AE-706, AE-707 | 3d |
| AE-806 | Contractor handoff documentation | All MVP epics | 4d |

### AE-801 — Evaluation corpus

**Acceptance criteria**

Corpus contains:

```markdown
question
expected knowledge IDs
expected evidence IDs
acceptable alternatives
```

Corpus is versioned with the repository.

**Estimate:** 3d

### AE-802 — Retrieval evaluation harness

**Acceptance criteria**

Automated evaluation reports:

- Recall@5
- Recall@10
- Precision@5
- Evidence Hit Rate
- Citation Correctness
- Version Correctness

Baseline results are committed before release.

**Estimate:** 4d

### AE-803 — Compiler quality evaluation

**Acceptance criteria**

Reports:

- schema validity;
- evidence coverage;
- unsupported claim rate;
- contradiction rate;
- review rate.

Failures against release thresholds block MVP sign-off.

**Estimate:** 4d

### AE-806 — Contractor handoff documentation

**Acceptance criteria**

Documentation covers:

- architecture;
- local setup;
- deployment;
- migrations;
- configuration;
- backup/restore;
- troubleshooting;
- API/OpenAPI;
- MCP;
- pipeline stages;
- operational runbook;
- dependency update process.

A second contractor can reproduce the environment using documentation alone.

**Estimate:** 4d

---

## Dependency Graph

The critical path is:

```markdown
AE-101
  │
  ├── AE-102 ── AE-104 ── AE-201
  │                         │
  │                         ├── AE-203 ── AE-205 ── AE-206
  │                         │
  │                         └── AE-204
  │
  └── AE-105

AE-201
  ↓
AE-301
  ↓
AE-303
  ↓
AE-304
  ↓
AE-305
  ↓
AE-401
  ↓
AE-402 → AE-403 → AE-404
                       ↓
                    AE-405
                       ↓
                AE-406 → AE-407
                            ↓
                         AE-408
                            │
                 ┌──────────┴──────────┐
                 ↓                     ↓
              AE-501                 AE-503
                 ↓                     │
              AE-502 ───────→ AE-504 ←┘
                                ↓
                             AE-505
                                ↓
                             AE-506
                                ↓
                             AE-507
                                ↓
                             AE-508
```

The **highest-risk critical path** is therefore:

**source acquisition → evidence normalization → LLM extraction → evidence binding → validation → versioned package → retrieval → MCP.**

The web console should not block that path except for operator authentication/review functionality.

---

## Recommended Jira/GitHub Labels

```markdown
epic
backend
frontend
database
pipeline
llm
retrieval
mcp
infrastructure
security
observability
testing
documentation
good-first-issue
critical-path
```

Additional priority labels:

```markdown
P0-mvp-blocker
P1-mvp
P2-post-mvp
```

---

## Contractor Effort Summary

| Epic | Estimated effort |
| --- | --- |
| EPIC-01 Foundation | 13d |
| EPIC-02 Persistence/state | 21d |
| EPIC-03 Acquisition/evidence | 19d |
| EPIC-04 Knowledge compiler | 32d |
| EPIC-05 Retrieval/MCP | 29d |
| EPIC-06 Console | 27d |
| EPIC-07 Reliability/security | 24d |
| EPIC-08 Evaluation/handoff | 21d |
| **Raw ticket total** | **186d** |

The raw total should **not** be interpreted as an 186-day sequential project. Several epics can run in parallel once the persistence contracts and interfaces stabilize.

### Practical contractor plan

For **one senior contractor**:

- **~26–30 weeks** including integration, stabilization and contingency.
- **~22–24 weeks** is achievable if scope remains strictly MVP and the contractor is strong across Python, PostgreSQL and React.
- Add a separate frontend contractor for the console if UI quality is important; this can reduce the critical backend path.

For **two contractors**:

```markdown
Contractor A
Backend / pipeline / database / retrieval / MCP

Contractor B
Frontend / QA / observability / deployment
```

A realistic target becomes **~14–18 weeks**, with the integration/reliability phase kept as a shared milestone.

---

## MVP Release Gate

The backlog should be considered **MVP-complete only when these tickets are green**:

```markdown
AE-102
AE-103
AE-201
AE-203
AE-204
AE-205
AE-206
AE-301
AE-303
AE-304
AE-305
AE-401
AE-403
AE-404
AE-405
AE-407
AE-408
AE-502
AE-503
AE-504
AE-507
AE-508
AE-603
AE-604
AE-605
AE-703
AE-704
AE-705
AE-802
AE-803
AE-805
AE-806
```

**The important architectural rule for the contractors:** do not allow tickets to “simplify” away immutable artifacts, database-backed idempotency, evidence provenance, or the separation between LangGraph workflow state and Aegis business state. Those are the four mechanisms that make the specification operationally trustworthy rather than merely an LLM pipeline.