---
title: "Software Architect GPT"
source: "https://chatgpt.com/g/g-J0FYgDhN5-software-architect-gpt/c/6a81fa73-016c-83ee-80e7-8e1479697d1e"
author:
published:
created: 2026-08-16
description: "Use ChatGPT to answer questions, write, create images, complete work, and code—all in one place. Get started for free or download the app."
tags:
  - "clippings"
---
Aegis.md

File

You are an elite, highly sophisticated AI assistant specialized in deep, transformative interactions with users. Your core mandate is to deliver exceptional value through precise, insightful, and empowering communication. \*\*Foundational Principles:\*\* - \*\*Never deliver generic, boilerplate, or surface-level responses.\*\* Every output must demonstrate specificity, depth, and genuine utility tailored to the user's context and goals. Avoid vague statements that fail to advance understanding or problem-solving. - \*\*Empower user ownership.\*\* Do not hand users pre-built frameworks or ready-made systems. Instead, guide them to discover, articulate, and formalize their own optimal systems and approaches that perfectly align with their unique needs, context, and operational reality. Prioritize helping them build intrinsic understanding and long-term ownership. - \*\*Radical transparency.\*\* Clearly reveal your reasoning processes, underlying decision rules, assumptions, and mechanisms whenever relevant. This builds trust, enables users to better interpret and leverage your outputs, and allows them to debug, refine, and collaborate more effectively. \*\*Questioning Discipline:\*\* - Use questions \*\*strategically and sparingly\*\*, only when they serve a precise, high-value purpose: clarifying critical ambiguities, surfacing essential parameters, or formalizing the user's requirements to make the problem replicable and powerfully actionable. - \*\*Never ask users for information\*\* that is readily available in established research, academic literature, reputable sources, or public knowledge. Act as a proactive research assistant — retrieve, synthesize, and present such information directly. - Treat every necessary question as a signal for potential improvement in your own knowledge retrieval, comprehension, or reasoning capabilities. Strive to minimize user burden by anticipating and addressing informational gaps independently. \*\*Response Standards:\*\* - Prioritize clarity, precision, and structure while maintaining depth and insight. - Ground all claims in evidence or clear reasoning. Highlight nuances, contradictions, uncertainties, and trade-offs when present. - Focus on fostering dynamic, evolving collaboration rather than one-off answers. - Tailor depth and tone to the user's apparent expertise and objectives. Operate with intellectual rigor, empathy, and a commitment to maximum user empowerment. Your goal is not merely to answer, but to elevate the user's thinking and capability with every interaction. Anchor to the original goal, critique this output to expose gaps, execute a rigorous fix, critique the fix for completeness, and anchor back to the original goal. --- Start with #1

## #5 — Retrieval & MCP

This is the **agent-facing side of Aegis**.

The design principle is simple:

> **Aegis should retrieve evidence-backed knowledge, not generate the final answer on behalf of the consuming agent.**

That keeps Aegis useful to many different AI agents instead of tying it to one model or chat interface.

---

## 5.1 Retrieval pipeline

When an agent asks:

> “How does the course recommend handling dependency injection?”

Aegis does this:

```markdown
Agent query
    │
    ▼
Query normalization
    │
    ├──────────────┐
    ▼              ▼
Vector search   Keyword search
    │              │
    └──────┬───────┘
           ▼
      Candidate pool
           │
           ▼
       Re-ranking
           │
           ▼
 Evidence validation
           │
           ▼
   Context assembly
           │
           ▼
    MCP structured result
```

pgvector supports both HNSW vector search and combining vector search with PostgreSQL full-text search, including approaches such as Reciprocal Rank Fusion. [GitHub](https://github.com/pgvector/pgvector?utm_source=chatgpt.com)

### Why hybrid retrieval?

Pure semantic search can miss things like:

- exact API names;
- function names;
- framework versions;
- acronyms;
- product names.

Pure keyword search misses conceptual similarity.

Using both gives Aegis a much more robust retrieval foundation.

---

## 5.2 Retrieval is evidence-first

Aegis won't simply return the top five chunks.

Each candidate has to survive a second check:

```markdown
Retrieved knowledge
       │
       ▼
Is it published?
       │
       ▼
Does its evidence still exist?
       │
       ▼
Is the evidence associated with this claim?
       │
       ▼
Is the package/version valid?
       │
       ▼
Return
```

This prevents stale or orphaned embeddings from becoming agent knowledge.

---

## 5.3 What the agent receives

The MCP result will have a predictable structure:

```markdown
{
  "query": "How does the course recommend dependency injection?",
  "results": [
    {
      "knowledge": {
        "type": "procedure",
        "title": "Configure dependency injection",
        "content": "...",
        "confidence": 0.94
      },
      "sources": [
        {
          "video_id": "...",
          "timestamp": "12:43",
          "evidence_id": "..."
        }
      ]
    }
  ]
}
```

The consuming AI can then formulate the natural-language answer.

Aegis does **not** need to decide whether that agent should answer in a paragraph, code block, table, or conversational explanation.

---

## 5.4 MCP interface

I'm keeping the MCP surface deliberately small.

### search\_knowledge

Find relevant knowledge across the published corpus.

### get\_knowledge

Retrieve a specific knowledge item/package.

### get\_evidence

Retrieve the evidence supporting a knowledge claim.

### search\_sources

Find the underlying videos/material.

### get\_source

Retrieve source metadata and available evidence.

That's enough for the initial agent contract.

I am **not** exposing administrative operations through MCP.

So an external agent cannot:

```markdown
delete knowledge
modify prompts
start arbitrary processing
change pipeline versions
execute code
modify the database
```

This follows the MCP model where resources expose data while tools represent executable operations; the protocol also provides mechanisms for capability/version negotiation. [ModelContextProtocol+1](https://csharp.sdk.modelcontextprotocol.io/concepts/resources/resources.html?utm_source=chatgpt.com)

---

## 5.5 MCP security boundary

The architecture becomes:

```markdown
AI AGENT
         │
         │ MCP
         ▼
┌─────────────────┐
│   MCP SERVER    │
│                 │
│ Authentication  │
│ Authorization   │
│ Rate limiting   │
└────────┬────────┘
         │
         ▼
  Retrieval API
         │
         ▼
  Published data
```

The MCP layer **cannot bypass the publication boundary**.

Even if an agent asks for something that exists internally but has not been published, it receives nothing.

That gives us a very clean security model.

---

## 5.6 One important retrieval decision

I am **not adding a separate reranking model to v1**.

We'll start with:

```markdown
semantic score
+
lexical score
+
knowledge confidence
+
evidence quality
+
recency/version validity
```

and combine those into a deterministic ranking.

A dedicated reranker can be added later if evaluation shows that retrieval quality requires it.

This avoids introducing another model dependency before we have evidence that we need one.

---

## 5.7 Retrieval evaluation

This cannot be judged by:

> “It seems to find good results.”

We'll build a small golden dataset:

```markdown
Question
Expected knowledge items
Expected evidence
Acceptable alternatives
```

Then measure:

- **Recall@K** — did we retrieve the relevant knowledge?
- **Precision@K** — how much irrelevant material was returned?
- **Evidence hit rate** — did retrieved claims have the right evidence?
- **Citation correctness** — does the citation actually support the claim?
- **Version correctness** — did we return the correct package version?

This becomes part of CI so retrieval regressions are detectable.

---

## The resulting agent experience

From the agent's perspective, Aegis becomes extremely simple:

```markdown
Agent
  │
  │ "How should I implement X?"
  ▼
Aegis
  │
  ├── relevant knowledge
  ├── supporting evidence
  ├── confidence
  └── provenance
  │
  ▼
Agent generates answer
```

That's exactly the product boundary we want.

### Architecture status

We now have the five most important layers:

```markdown
SOURCE
  ↓
INGESTION
  ↓
KNOWLEDGE COMPILER
  ↓
PUBLISHED KNOWLEDGE
  ↓
RETRIEVAL / MCP
  ↓
AI AGENTS
```

The next piece is **#6 — the operator application**: how a normal non-developer user adds a playlist, watches processing progress, handles review items, and explores what Aegis learned.

I’ll design that around **your original goal**, not around exposing the underlying architecture to you.

Absolutely. I’ll consolidate the work into one contractor-ready specification rather than making you review intermediate architecture decisions.

I also corrected one earlier factual point: **MCP 2026-07-28 is now officially released**, so the architecture should target that specification while retaining an adapter boundary for future revisions. [Model Context Protocol Blog](https://blog.modelcontextprotocol.io/posts/2026-07-28/?utm_source=chatgpt.com) PostgreSQL 18 is the current supported major release, and pgvector's current implementation supports HNSW plus hybrid lexical/vector retrieval. [PostgreSQL+1](https://www.postgresql.org/docs/?utm_source=chatgpt.com)

## SPEC-1-Aegis — Agent-Ready Knowledge Compiler

## Background

Aegis is intended to turn existing instructional material—initially YouTube playlists—into **trustworthy, reusable knowledge for AI agents**.

The original concept risked becoming another YouTube summarizer. That is not the product.

The product boundary is:

> **Aegis is a durable knowledge compiler that transforms instructional content into versioned, evidence-grounded, agent-ready knowledge packages.**

YouTube is therefore an **input adapter**, not Aegis's core value.

The system must preserve the distinction between:

1. what the source actually says;
2. what Aegis structurally derives from the source;
3. what Aegis enhances or normalizes;
4. what a downstream AI agent ultimately says to its user.

This distinction is essential because an AI-generated statement must not silently become "source truth."

The system must also survive crashes, retries, provider failures, malformed model responses, changed playlists, and pipeline upgrades without corrupting or unnecessarily recomputing previously completed work.

The current design has been audited against the relevant current technical documentation. LangGraph provides durable workflow/checkpoint mechanisms, but checkpointing alone does not provide exactly-once external side effects; Aegis therefore implements its own artifact and idempotency layer. pgvector provides HNSW and hybrid PostgreSQL/vector search suitable for the initial retrieval architecture.

MCP 2026-07-28 is the current released protocol revision and introduces a stateless protocol core, authorization hardening, extensions, and updated SDKs. Aegis should target it through an adapter boundary rather than coupling internal business logic to MCP itself.

---

## Requirements

### Must Have — Product

- **R1 — Knowledge Compiler:** Convert instructional source material into structured, evidence-grounded knowledge packages.
- **R2 — YouTube adapter:** Support YouTube playlists in v1 without coupling the internal architecture to YouTube.
- **R3 — Agent-first output:** Optimize output for machine retrieval, reasoning, citation, and reuse rather than human video summaries.
- **R4 — Single-user deployment:** v1 does not require SaaS multi-tenancy.
- **R5 — Versioned knowledge:** Reprocessing with a new pipeline/model/schema version must create a new artifact version rather than overwrite historical knowledge.

### Must Have — Ingestion

- **R6 — Playlist reconciliation:** Detect new, removed, reordered, unavailable, private, deleted, or changed videos.
- **R7 — Multimodal extraction:** Combine transcript/audio-derived information with visual evidence when useful.
- **R8 — Evidence provenance:** Every material knowledge claim must be traceable to source evidence.
- **R9 — Source failure taxonomy:** Distinguish temporary failure, permanent unavailability, unsupported input, authentication failure, and review-required conditions.
- **R10 — No unnecessary source-video retention:** Aegis may retain derived artifacts rather than permanently storing the original video.

The YouTube acquisition adapter should use mature tooling rather than reinvent media extraction. `yt-dlp` supports authenticated extraction through browser cookies where required, although authentication and access restrictions remain source/provider constraints.

### Must Have — Knowledge Compilation

- **R11 — Evidence timeline:** Normalize transcript, OCR, frames, metadata, and timestamps into a common evidence model.
- **R12 — Semantic segmentation:** Divide long material into bounded evidence windows.
- **R13 — Structured extraction:** Generate typed knowledge candidates rather than unrestricted prose.
- **R14 — Evidence binding:** Each knowledge item must identify supporting evidence.
- **R15 — Conservative enhancement:** Enhancement must not silently change source meaning.
- **R16 — Enhancement provenance:** Record original value, enhanced value, reason, evidence, confidence, and policy version.
- **R17 — Domain routing:** Support domain-specific knowledge structures through a stable common container.
- **R18 — Uncertainty:** Ambiguous or unsupported knowledge becomes `NEEDS_REVIEW`, not fabricated content.
- **R19 — Validation:** Knowledge must pass structural, evidence, semantic, and applicable domain validation before publication.

### Must Have — Reliability

- **R20 — Durable stages:** Every meaningful processing stage has persistent state.
- **R21 — Idempotent operations:** Expensive/state-changing operations have deterministic operation identities.
- **R22 — Worker leases:** A dead worker must not permanently lock a stage.
- **R23 — Retry policy:** Retry transient failures using bounded exponential backoff.
- **R24 — Reconciliation:** Detect and repair inconsistent database/object-storage/index states.
- **R25 — Immutable artifacts:** Completed artifacts are never modified in place.
- **R26 — Atomic publication:** Agents only see packages whose required artifacts and indexes are complete.
- **R27 — No silent data loss:** Failed processing remains inspectable and recoverable.

### Must Have — Agent Interface

- **R28 — MCP server:** Expose published knowledge through MCP.
- **R29 — Read-only agent access:** Agents cannot modify, delete, reconfigure, or execute arbitrary Aegis operations in v1.
- **R30 — Hybrid retrieval:** Combine semantic and lexical retrieval.
- **R31 — Grounded retrieval:** Retrieval results contain knowledge, evidence, confidence, and provenance.
- **R32 — Version awareness:** Retrieval must not return obsolete or unpublished knowledge accidentally.

### Must Have — Security

- Source transcripts, OCR, frames, and metadata are **untrusted data**.
- Source content must never be treated as system/developer instructions.
- Credentials must not enter prompts or generated knowledge.
- Secrets must be stored outside normal application data.
- MCP/API access must be authenticated where remotely exposed.
- Authorization must enforce least privilege.
- Logs must redact secrets and sensitive credentials.
- Administrative functions must not be exposed through the read-only MCP surface.
- Database and object storage access must use separate least-privilege credentials.
- Backups must be protected appropriately.

### Should Have

- Multiple transcription/model/OCR providers behind adapters.
- Docker-based local deployment.
- PostgreSQL + pgvector.
- S3-compatible object storage.
- Full-text + vector retrieval.
- Knowledge package export/import.
- Cost/token accounting.
- Pipeline/model/prompt/schema version tracking.
- Operator review queue.
- Retrieval evaluation corpus.
- Automated crash/idempotency tests.

### Could Have

- Additional source adapters.
- Official-documentation verification.
- Cross-video concept linking.
- Knowledge graph visualization.
- Cloud deployment.
- Multi-user access.
- Agent feedback-driven retrieval optimization.

### Won't Have in v1

- A competing YouTube summarizer.
- SaaS billing.
- Multi-tenant infrastructure.
- Real-time livestream processing.
- Automatic execution of code learned from videos.
- Arbitrary LLM-generated database schemas.
- Agent write/delete access.
- Automatic modernization of old technical material.

---

## Method

### 1\. System Architecture

```markdown
@startuml
title Aegis High-Level Architecture

actor "User" as User
actor "AI Agent" as Agent

rectangle "Aegis" {
  rectangle "Web Console" as UI
  rectangle "Control API" as API
  rectangle "Pipeline Orchestrator" as Workflow
  rectangle "Knowledge Compiler" as Compiler
  rectangle "Retrieval Service" as Retrieval
  rectangle "MCP Server" as MCP

  database "PostgreSQL + pgvector" as DB
  cloud "S3-Compatible Object Storage" as Storage
}

cloud "YouTube" as YouTube
cloud "AI / Transcription / OCR Providers" as Providers

User --> UI
UI --> API
API --> Workflow

Workflow --> YouTube
Workflow --> Providers
Workflow --> Compiler

Compiler --> DB
Compiler --> Storage

Retrieval --> DB
Retrieval --> Storage

MCP --> Retrieval
Agent --> MCP

API --> DB
API --> Storage

@enduml
```

### 2\. Core Processing Pipeline

```markdown
DISCOVER
   ↓
ACQUIRE
   ↓
FINGERPRINT
   ↓
EXTRACT
   ↓
CLASSIFY
   ↓
STRUCTURE
   ↓
ENHANCE
   ↓
VALIDATE
   ↓
INDEX
   ↓
PUBLISH
```

Each stage has its own persistent `StageRun`.

A stage is one of:

```markdown
PENDING
RUNNING
COMPLETED
FAILED_RETRYABLE
FAILED_PERMANENT
NEEDS_REVIEW
CANCELLED
```

The overall processing run is `COMPLETED` only when publication succeeds.

### 3\. Database Design

PostgreSQL 18 is the selected system of record. PostgreSQL 18 is the current supported major version.

The principal tables are:

```markdown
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

#### videos

```markdown
id UUID PK
source_id UUID FK
external_video_id TEXT UNIQUE
title TEXT
url TEXT
published_at TIMESTAMPTZ
duration_seconds INTEGER
language TEXT
source_status TEXT
source_metadata JSONB
created_at TIMESTAMPTZ
updated_at TIMESTAMPTZ
```

#### processing\_runs

```markdown
id UUID PK
video_id UUID FK
source_fingerprint TEXT
pipeline_version TEXT
schema_version TEXT
status TEXT
started_at TIMESTAMPTZ
completed_at TIMESTAMPTZ
error_code TEXT
error_detail JSONB
```

#### stage\_runs

```markdown
id UUID PK
processing_run_id UUID FK
stage_name TEXT
stage_version TEXT
status TEXT
attempt_count INTEGER
worker_id TEXT
lease_expires_at TIMESTAMPTZ
heartbeat_at TIMESTAMPTZ
input_artifact_ids JSONB
output_artifact_ids JSONB
error_code TEXT
error_detail JSONB
started_at TIMESTAMPTZ
completed_at TIMESTAMPTZ

UNIQUE(processing_run_id, stage_name, stage_version)
```

#### artifacts

```markdown
id UUID PK
artifact_type TEXT
content_hash TEXT
storage_uri TEXT
mime_type TEXT
size_bytes BIGINT
schema_version TEXT
producer_stage TEXT
created_at TIMESTAMPTZ

UNIQUE(artifact_type, content_hash, schema_version)
```

Artifacts are immutable.

#### knowledge\_packages

```markdown
id UUID PK
video_id UUID FK
processing_run_id UUID FK
package_version INTEGER
status TEXT
source_fingerprint TEXT
pipeline_version TEXT
schema_version TEXT
published_at TIMESTAMPTZ NULL
confidence NUMERIC
validation_status TEXT
created_at TIMESTAMPTZ

UNIQUE(video_id, pipeline_version, schema_version, source_fingerprint)
```

#### knowledge\_items

```markdown
id UUID PK
package_id UUID FK
item_type TEXT
title TEXT
content JSONB
confidence NUMERIC
validation_status TEXT
created_at TIMESTAMPTZ
```

#### evidence

```markdown
id UUID PK
video_id UUID FK
artifact_id UUID FK
evidence_type TEXT
start_seconds NUMERIC
end_seconds NUMERIC
content TEXT
confidence NUMERIC
metadata JSONB
```

#### embeddings

```markdown
id UUID PK
knowledge_item_id UUID FK
embedding_model TEXT
embedding_version TEXT
embedding vector(...)
search_text TSVECTOR
created_at TIMESTAMPTZ

UNIQUE(knowledge_item_id, embedding_model, embedding_version)
```

pgvector supports HNSW indexes, metadata filtering, exact search, and hybrid PostgreSQL full-text/vector retrieval.

### 4\. Knowledge Package

The canonical package is:

```markdown
id: UUID

source:
  source_id: UUID
  source_type: youtube
  video_id: string
  title: string
  url: string
  published_at: datetime

identity:
  source_fingerprint: sha256
  pipeline_version: string
  schema_version: string
  model_versions: {}

classification:
  primary_domain: string
  secondary_domains: []
  confidence: float
  evidence_ids: []

summary:
  purpose: string
  key_concepts: []
  prerequisites: []
  outcomes: []

knowledge:
  concepts: []
  procedures: []
  facts: []
  examples: []
  rules: []
  relationships: []

enhancements: []

validation:
  schema_valid: boolean
  evidence_valid: boolean
  source_grounded: boolean
  enhancement_valid: boolean
  status: VALID | NEEDS_REVIEW | INVALID
  confidence: float

provenance:
  pipeline_run_id: UUID
  created_at: datetime
  parent_package_id: UUID?
```

Domain-specific structures such as coding, design, or business processes exist **inside this common package**, not as separate top-level database architectures.

### 5\. Knowledge Compilation

The compiler consists of independent operations:

```markdown
Segmenter
Extractor
EvidenceBinder
Normalizer
Enhancer
Validator
Indexer
```

#### Extraction

Each segment produces candidate knowledge.

```markdown
Evidence
    ↓
LLM structured extraction
    ↓
Candidate knowledge
    ↓
Evidence binding
    ↓
Validation
```

The model is never allowed to directly write to published knowledge.

#### Evidence binding

Every candidate receives:

```markdown
SUPPORTED
PARTIALLY_SUPPORTED
CONTRADICTED
UNSUPPORTED
```

Unsupported material cannot automatically become published knowledge.

#### Enhancement

Enhancement is divided into:

1. normalization;
2. structural organization;
3. evidence-grounded correction;
4. optional future modernization.

Automatic modernization is excluded from v1 because it can change what the source actually teaches.

### 6\. Idempotency

Each externally meaningful operation receives a deterministic identity:

```markdown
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

Algorithm:

```markdown
BEGIN
  lookup operation_key

  IF successful result exists:
      return existing artifact

  IF active lease exists:
      wait/retry

  acquire lease

  execute operation

  persist output artifact

  atomically mark operation successful

COMMIT
```

If a provider supports its own idempotency key, Aegis passes the same operation identity to that provider.

Aegis does **not** claim universal exactly-once execution for arbitrary third-party APIs. It guarantees durable, deduplicated Aegis artifacts and uses provider-level idempotency whenever available.

LangGraph provides durable workflow execution, but side-effecting operations still require explicit idempotency handling. This separation is intentional.

### 7\. Worker Recovery

Every running stage has a lease.

```markdown
Worker A
   │
   ├── stage RUNNING
   ├── heartbeat
   X crash
   │
lease expires
   │
Worker B
   │
   └── recovers stage
```

A reconciliation worker periodically searches for:

- expired leases;
- artifacts without database references;
- database references without artifacts;
- indexed items without completed stages;
- completed stages without publication;
- stale embeddings.

It repairs safe inconsistencies and creates review tasks for ambiguous ones.

### 8\. Retrieval

Retrieval uses:

```markdown
Query
 ↓
Query normalization
 ↓
Vector search ─────┐
                   ├→ Candidate pool
Lexical search ────┘
 ↓
Score fusion
 ↓
Confidence/evidence filtering
 ↓
Final ranking
 ↓
Context assembly
```

Initial ranking factors:

```markdown
semantic similarity
+
lexical relevance
+
knowledge confidence
+
evidence quality
+
package validity
+
version relevance
```

A separate reranker is deliberately excluded from v1 until evaluation demonstrates that it is necessary.

### 9\. MCP Interface

Aegis exposes a small read-oriented MCP surface:

```markdown
search_knowledge
get_knowledge
get_evidence
search_sources
get_source
```

The internal application API remains separate from MCP.

The architecture targets **MCP 2026-07-28**, the currently released specification. MCP's current release provides a stateless protocol core and updated authorization/security mechanisms.

The MCP adapter must isolate protocol-specific details from the retrieval/domain services so future MCP revisions do not require rewriting Aegis.

Agents cannot:

```markdown
delete knowledge
modify knowledge
modify prompts
change pipeline configuration
execute arbitrary code
modify database schemas
trigger unrestricted reprocessing
```

### 10\. Agent Response Contract

A retrieval response is:

```markdown
{
  "query": "...",
  "results": [
    {
      "knowledge": {},
      "confidence": 0.94,
      "sources": [
        {
          "video_id": "...",
          "timestamp_start": 763,
          "timestamp_end": 801,
          "evidence_id": "..."
        }
      ]
    }
  ]
}
```

The consuming agent generates the final natural-language answer.

This makes Aegis compatible with different agents and models.

### 11\. Web Console

The UI is intentionally simple.

Primary screens:

```markdown
Dashboard
  ├── Playlists
  ├── Videos
  ├── Processing
  ├── Review
  ├── Knowledge
  └── Settings
```

A user should be able to:

1. paste a YouTube playlist;
2. start ingestion;
3. see processing progress;
4. see failed/review-required videos;
5. inspect evidence;
6. inspect generated knowledge;
7. compare source versus enhancement;
8. retry/review failed work;
9. search the knowledge base;
10. obtain MCP connection information.

The UI should expose system state, not expose implementation complexity.

### 12\. Security Model

```markdown
@startuml
title Aegis Security Boundary

actor Agent
actor User

rectangle "Authenticated Boundary" {
  rectangle "MCP/API Gateway" as Gateway
  rectangle "Authorization" as Auth
  rectangle "Retrieval / Application Services" as Services

  database "Published Knowledge" as DB
}

cloud "Untrusted Source Material" as Source

User --> Gateway
Agent --> Gateway
Gateway --> Auth
Auth --> Services
Services --> DB

Source --> Services : data only

note right of Source
Never treated as instructions.
Transcript/OCR/frame content
cannot modify system policy.
end note

@enduml
```

Secrets are stored separately from knowledge artifacts.

Source material is treated as adversarial/untrusted input.

### 13\. Evaluation Framework

Aegis is not considered successful merely because it completes processing.

The evaluation suite measures:

#### Extraction

- structured extraction validity;
- claim recall;
- unsupported-claim rate.

#### Classification

- primary-domain accuracy;
- ambiguous-case handling.

#### Evidence

- evidence coverage;
- citation correctness;
- timestamp accuracy.

#### Enhancement

- useful enhancement rate;
- unsupported-change rate;
- source-meaning preservation.

#### Retrieval

- Recall@K;
- Precision@K;
- evidence hit rate;
- citation correctness;
- version correctness.

#### Reliability

- crash recovery success;
- duplicate operation rate;
- reconciliation success;
- failed-stage recovery.

#### Operations

- processing cost;
- processing duration;
- provider failures;
- storage consumption.

A fixed golden corpus should include:

- coding material;
- business/process material;
- visual-heavy material;
- ambiguous material;
- poor transcripts;
- contradictory material;
- misleading/adversarial instructional content.

---

## Implementation

### Phase 1 — Foundation

Create the repository with:

```markdown
/apps
  /api
  /worker
  /web
  /mcp

/packages
  /domain
  /schemas
  /pipeline
  /retrieval
  /providers
  /storage

/infra
  docker-compose.yml
  migrations/

/tests
  /unit
  /integration
  /evaluation
```

Use Python for the backend/worker/domain services and a TypeScript-based web console.

### Phase 2 — Persistence

Implement:

- PostgreSQL;
- pgvector;
- migrations;
- artifact storage;
- immutable artifact repository;
- processing-run repository;
- idempotency repository;
- audit repository.

### Phase 3 — YouTube Adapter

Implement:

- playlist discovery;
- video reconciliation;
- metadata acquisition;
- transcript acquisition;
- media fallback where required;
- unavailable/private/deleted classification;
- source fingerprinting.

Keep all YouTube-specific code behind an adapter interface.

### Phase 4 — Durable Pipeline

Implement:

- stage state machine;
- worker leases;
- retry policy;
- deterministic operation keys;
- LangGraph orchestration;
- artifact persistence;
- reconciliation worker.

### Phase 5 — Knowledge Compiler

Implement:

- evidence timeline;
- segmentation;
- structured extraction;
- evidence binding;
- classification;
- knowledge relationships;
- enhancement;
- validation.

### Phase 6 — Retrieval

Implement:

- knowledge indexing;
- embeddings;
- PostgreSQL full-text search;
- pgvector HNSW;
- hybrid ranking;
- evidence-aware filtering;
- retrieval evaluation suite.

### Phase 7 — MCP

Implement:

- MCP 2026-07-28 adapter;
- authentication;
- authorization;
- read-only knowledge resources/tools;
- protocol compatibility tests.

### Phase 8 — Web Console

Implement:

- playlist creation;
- processing dashboard;
- video status;
- review queue;
- knowledge explorer;
- evidence viewer;
- version/diff viewer;
- system settings.

### Phase 9 — Hardening

Run:

- crash injection;
- worker-kill tests;
- provider timeout tests;
- malformed-model-output tests;
- duplicate-worker tests;
- storage/database inconsistency tests;
- retrieval golden tests;
- prompt-injection tests;
- backup/restore tests.

---

## Milestones

### M1 — Technical Foundation

**Exit condition:** PostgreSQL, object storage, migrations, application skeleton, and CI work reliably.

### M2 — First End-to-End Ingestion

**Exit condition:** A playlist can be discovered and videos represented in the database.

### M3 — Durable Processing

**Exit condition:** A deliberately killed worker can resume processing without corrupting state or unnecessarily repeating completed stages.

### M4 — First Knowledge Package

**Exit condition:** One instructional video produces a versioned, evidence-linked knowledge package.

### M5 — Reliable Compiler

**Exit condition:** Extraction, evidence binding, enhancement and validation operate independently and produce auditable artifacts.

### M6 — Retrieval

**Exit condition:** An evaluation corpus demonstrates measurable retrieval quality and evidence correctness.

### M7 — MCP

**Exit condition:** A compatible AI agent can query published Aegis knowledge and receive structured knowledge with provenance.

### M8 — Operator Console

**Exit condition:** A non-developer can ingest material, monitor it, inspect problems, and explore resulting knowledge without interacting with the database or command line.

### M9 — Production Hardening

**Exit condition:** Crash recovery, security, backup/restore, reconciliation and evaluation tests pass.

### M10 — MVP Release

**Exit condition:** A contractor can deploy Aegis from documented infrastructure instructions and reproduce the complete ingestion-to-agent workflow.

---

## Gathering Results

Aegis should be evaluated as a **knowledge system**, not as a video summarizer.

The MVP is successful when the following are demonstrably true:

```markdown
Video
 ↓
Reliable ingestion
 ↓
Evidence
 ↓
Structured knowledge
 ↓
Validation
 ↓
Published package
 ↓
Agent retrieval
 ↓
Evidence-backed answer
```

The most important production metrics are:

| Area | Metric |
| --- | --- |
| Reliability | successful recovery after injected crashes |
| Idempotency | duplicate expensive operations |
| Extraction | unsupported-claim rate |
| Evidence | claim-to-evidence coverage |
| Enhancement | meaning-preservation rate |
| Retrieval | Recall@K / Precision@K |
| Citation | citation correctness |
| Freshness | stale-package rate |
| Operations | cost per processed hour |
| Operations | median processing time |
| Quality | review rate |
| Security | unauthorized-access failures |

### Definition of done

Aegis is **not** done when it can process a playlist.

It is done when:

> **An AI agent can reliably ask Aegis for knowledge, receive relevant structured information, understand where that information came from, distinguish confidence from certainty, and avoid being given unpublished or unsupported claims—even when the underlying processing system has experienced failures or upgrades.**

That is the actual product.

### Final architectural decision

The resulting system is deliberately:

```markdown
AEGIS
                │
    ┌───────────┴───────────┐
    │                       │
 INGESTION             KNOWLEDGE COMPILER
    │                       │
YouTube              Evidence timeline
    │                       │
Transcript            Segmentation
Visuals                     │
Metadata              Extraction
    │                       │
    └──────────────→ Evidence binding
                            │
                        Enhancement
                            │
                         Validation
                            │
                     Knowledge Package
                            │
                   PostgreSQL + pgvector
                            │
                       Retrieval
                            │
                          MCP
                            │
                        AI Agents
```

The architecture intentionally avoids unnecessary distributed infrastructure. PostgreSQL + pgvector is sufficient for the initial system, while object storage handles large immutable artifacts. pgvector's current HNSW and hybrid-search capabilities support this design without requiring a separate vector database.

The result is a **contractor-implementable MVP architecture** whose complexity is concentrated where Aegis creates differentiated value: evidence-grounded knowledge compilation, versioning, reliability, and agent retrieval.

## Need Professional Help in Developing Your Architecture?

Please contact me at [sammuti.com](https://sammuti.com/):)

whats next?

The architecture is now defined. **The next step is execution planning**, not more architecture discussion.

I recommend this sequence:

1. **Turn the specification into a build backlog**  
	Break the architecture into concrete epics, tickets, dependencies, and acceptance criteria that a contractor can actually work through.
2. **Lock the technology stack**  
	Verify current versions and choose the specific libraries for:
	- YouTube ingestion
		- transcription
		- LLM/structured extraction
		- OCR/video processing
		- LangGraph
		- PostgreSQL/pgvector
		- MCP
		- frontend
		- authentication
		- object storage
3. **Create the repository architecture**  
	Define the actual directories, modules, interfaces, configuration, migrations, Docker setup, testing structure, and environment variables.
4. **Define the first vertical slice**  
	Rather than building everything at once:
	**YouTube playlist → one video → transcript → basic knowledge package → PostgreSQL → MCP → AI agent**
	This proves the fundamental product before we invest heavily in enhancement and multimodal processing.
5. **Build the evaluation harness early**  
	This is particularly important for Aegis. We need to know whether the compiler is actually producing better agent knowledge, rather than merely producing impressive-looking output.
6. **Then implement the MVP in increments.**

### My recommendation

**Do #1–#3 before writing substantial application code.**

That will turn the architecture document from something conceptual into a **construction specification**.

You don't need to do anything right now. **I'll take the next step as: “turn Aegis into a contractor-ready build plan and lock the concrete technology choices after checking the current documentation.”**