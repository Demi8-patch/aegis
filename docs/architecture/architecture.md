# Aegis Architecture Specification

## 1. System Overview & Core Philosophy

**Aegis** is a durable knowledge compiler that converts instructional video content (starting with YouTube playlists in v1) into versioned, evidence-grounded, agent-ready knowledge packages exposed via the Model Context Protocol (MCP 2026-07-28).

Unlike typical AI summarizers that generate ephemeral, unverified text blobs, Aegis operates on the principles of a formal optimizing compiler:
1. **Durable Knowledge Compiler, Not a Summarizer**: Content is parsed, tokenized, semantically segmented, structured into normalized concepts/procedures/rules, bound to exact timestamped source evidence, validated against strict truth criteria, indexed into hybrid search vectors, and packaged into versioned knowledge units.
2. **PostgreSQL 18 + pgvector as the Authoritative Source of Truth**: Processing state, entity lifecycles, and published knowledge are permanently stored in PostgreSQL. Workflow orchestration engines (such as LangGraph) execute state transitions but do not own the canonical system state.
3. **Pure Domain Boundary**: The `packages/domain` layer defines pure business entities, value objects, and domain invariants without any external framework dependencies (zero FastAPI, zero LangGraph, zero PostgreSQL, zero provider SDKs).
4. **Deterministic Idempotency**: All expensive computational and LLM extraction operations are keyed deterministically via SHA256 hashes of inputs, model parameters, and schema versions.
5. **Content-Addressed Immutable Artifacts**: All intermediate and final data objects (transcripts, segmented ASTs, structured schemas, validation reports) are stored in S3/MinIO using their content hash as the object key.
6. **Strict Evidence Provenance**: Every extracted knowledge claim must be bound to verifiable timestamped transcript segments or visual evidence. Unsupported claims are flagged and routed to operator review.

---

## 2. Component Topology & Architecture

```mermaid
flowchart TD
    subgraph Ingestion & Sources
        YT[YouTube Playlist / Videos]
        EXT[External Video Adapters]
    end

    subgraph Aegis Control & Processing
        API[FastAPI Control API<br/>:8000]
        WORKER[Background Worker & Pipeline Engine<br/>LangGraph 1.2]
        RECON[Reconciler Daemon<br/>Heartbeat & Lease Scavenger]
        WEB[Next.js 16 Operator Console<br/>:3000]
    end

    subgraph MCP Integration
        MCP[Read-Only MCP Server<br/>stdio / Streamable HTTP :8001]
        AGENT[AI Agents & LLM Clients<br/>Claude Desktop, Cursor, IDEs]
    end

    subgraph Storage & Persistence
        PG[(PostgreSQL 18 + pgvector<br/>16 Relational Tables)]
        S3[(S3 / MinIO Object Storage<br/>Immutable Artifacts)]
    end

    subgraph External AI Services
        OAI[OpenAI Responses API<br/>GPT-5.6 Extractor / text-embedding-3-small]
    end

    YT -->|Discover & Download| WORKER
    EXT -->|Discover & Download| WORKER
    API -->|Enqueue Runs / Manage| PG
    WORKER -->|Acquire Leases / Commit State| PG
    WORKER -->|Store / Load Immutable Artifacts| S3
    WORKER -->|Structured Extraction & Embeddings| OAI
    RECON -->|Scan Expired Leases & Stale Runs| PG
    WEB -->|REST API Operations| API
    AGENT -->|MCP Tool Invocations| MCP
    MCP -->|Hybrid Vector + Full-Text Search| PG
```

### Component Roles

* **FastAPI Control API (`apps/api`)**: High-performance REST gateway exposing endpoints for source ingestion, video lifecycle queries, run orchestration, evidence inspection, operator review approvals, and hybrid search.
* **Background Worker & Reconciler (`apps/worker`)**: Daemon polling pending pipeline runs, acquiring distributed worker leases, executing the 10-stage compilation pipeline, generating content-addressed artifacts, and continuously reconciling orphaned leases or interrupted executions.
* **Read-Only MCP Server (`apps/mcp`)**: Implements the Model Context Protocol (MCP 2026-07-28) providing 5 read-only tools (`search_knowledge`, `get_knowledge`, `get_evidence`, `search_sources`, `get_source`) over standard input/output (stdio) and Streamable HTTP.
* **Operator Console (`apps/web`)**: Next.js 16 (React 19 + TypeScript) dashboard providing playlist discovery, video pipeline status monitoring, evidence timeline exploration, review queue resolution, and knowledge search diagnostics.
* **Persistence Layer (`packages/database`)**: PostgreSQL 18 with the `pgvector` 0.8.6 extension managing 16 core relational models, HNSW vector indexes, and TSVECTOR full-text indexes.
* **Artifact Storage (`packages/storage`)**: Content-addressed object store interfacing with AWS S3 in production or MinIO in local development.

---

## 3. Data Model & 16 Core Entities

```mermaid
erDiagram
    sources ||--o{ playlists : contains
    sources ||--o{ videos : contains
    playlists ||--o{ playlist_memberships : has
    videos ||--o{ playlist_memberships : belongs_to
    videos ||--o{ processing_runs : executes
    videos ||--o{ evidence : extracts
    processing_runs ||--o{ stage_runs : records
    processing_runs ||--o{ knowledge_packages : compiles
    stage_runs ||--o{ artifacts : produces
    knowledge_packages ||--o{ knowledge_items : contains
    knowledge_packages ||--o{ knowledge_relationships : defines
    knowledge_items ||--o{ embeddings : vectorizes
    knowledge_items ||--o{ review_tasks : triggers
    idempotency_records ||--o{ stage_runs : keys
    pipeline_versions ||--o{ processing_runs : configures
    audit_events }|--|| processing_runs : audits
```

### Table Definitions

| Table Name | Primary Role & Description | Key Constraints & Invariants |
| :--- | :--- | :--- |
| `sources` | External content root registry (YouTube channels, playlists, URLs). | Unique `(source_type, external_id)`. |
| `playlists` | Playlist metadata, channel references, and aggregate properties. | Foreign key to `sources.id`. |
| `playlist_memberships` | Ordered mapping linking videos to playlists. | Composite unique `(playlist_id, video_id)`. |
| `videos` | Logical video records with external IDs, durations, and statuses. | Unique `(source_id, external_video_id)`. |
| `processing_runs` | End-to-end compilation run per video fingerprint and version. | Tracks run state machine (`PENDING` to `COMPLETED`). |
| `stage_runs` | Individual stage executions tracking attempt counts and worker leases. | Foreign key to `processing_runs.id`. |
| `artifacts` | Immutable, content-addressed blobs stored in S3/MinIO. | Unique `artifact_hash` (SHA256). |
| `evidence` | Atomic timestamped transcript chunks and visual snippets. | Bounded `start_seconds` and `end_seconds`. |
| `knowledge_packages` | Versioned, validated packages of structured knowledge. | Unique `(video_id, package_version)`. |
| `knowledge_items` | Individual atomic concepts, procedures, rules, and warnings. | Bound to list of `evidence_ids`. |
| `knowledge_relationships` | Semantic directed graphs connecting knowledge items (`PREREQUISITE`, etc.). | Foreign keys to source and target items. |
| `embeddings` | High-dimensional vector representations and full-text vectors. | HNSW cosine index on `pgvector`. |
| `idempotency_records` | Deterministic cache and worker lease locks for pipeline stages. | Unique `operation_key`. |
| `review_tasks` | Human-in-the-loop review queue for ambiguous or ungrounded claims. | Tracks operator resolution notes and status. |
| `pipeline_versions` | Immutable registry of pipeline configurations and ranking weights. | Unique `version_tag`. |
| `audit_events` | Immutable historical log of all state transitions and system actions. | Append-only journal. |

---

## 4. Processing Lifecycle & 10-Stage Pipeline

The compilation pipeline operates as a deterministic, directed acyclic graph composed of 10 discrete stages. Each stage is strictly isolated, idempotent, and produces verifiable artifacts.

```mermaid
graph LR
    S1[1. Discover] --> S2[2. Acquire]
    S2 --> S3[3. Evidence]
    S3 --> S4[4. Segment]
    S4 --> S5[5. Structure]
    S5 --> S6[6. Bind Evidence]
    S6 --> S7[7. Enhance]
    S7 --> S8[8. Validate]
    S8 --> S9[9. Index]
    S9 --> S10[10. Publish]
```

### Stage Details

1. **Stage 1 — Discover**:
   * *Input*: Source playlist or video URL.
   * *Process*: Connects to YouTube metadata APIs via `yt-dlp`, queries playlist video lists, extracts video metadata, channel details, and upload dates.
   * *Output*: Registered `sources`, `playlists`, and `videos` entities; raw metadata JSON artifact.
2. **Stage 2 — Acquire**:
   * *Input*: Video record and URL.
   * *Process*: Extracts timed text tracks (captions/transcripts) and video metadata streams. Handles language selection and fallback hierarchies.
   * *Output*: Raw timed transcript JSON artifact.
3. **Stage 3 — Evidence Extraction & Normalization**:
   * *Input*: Raw timed transcript artifact.
   * *Process*: Cleans caption formatting artifacts, removes sound tags (e.g. `[Applause]`), normalizes punctuation and casing, segments into atomic evidence intervals with exact start/end seconds and millisecond precision.
   * *Output*: Normalized `evidence` records in PostgreSQL and normalized evidence JSON artifact.
4. **Stage 4 — Semantic Segmentation**:
   * *Input*: Normalized evidence stream.
   * *Process*: Analyzes topical transitions, topic shifts, code demonstration boundaries, and discourse markers to partition the continuous evidence stream into cohesive semantic chapters.
   * *Output*: Segmented chapter JSON artifact.
5. **Stage 5 — Structured Knowledge Extraction**:
   * *Input*: Semantic segments and evidence items.
   * *Process*: Invokes OpenAI Responses API (GPT-5.6) with strict JSON Schema output enforcement to extract structured items: `CONCEPT`, `PROCEDURE`, `RULE`, `WARNING`, `EXAMPLE`, `REFERENCE`.
   * *Output*: Raw extracted knowledge items artifact.
6. **Stage 6 — Evidence Binding**:
   * *Input*: Extracted knowledge items and evidence database records.
   * *Process*: Computes lexical and semantic alignment between each extracted claim and the source evidence intervals. Binds exact `evidence_ids` to knowledge items and assigns an `evidence_support` status (`SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`).
   * *Output*: Evidence-bound knowledge items artifact.
7. **Stage 7 — Structural Enhancement & Normalization**:
   * *Input*: Bound knowledge items.
   * *Process*: Performs non-destructive structural normalization: deduplicates redundant terminology, standardizes markdown syntax, detects cross-item semantic relationships (`REQUIRES`, `PRECEDES`, `CONTRASTS_WITH`, `ILLUSTRATES`). **Rule**: Never invents facts or silently modernizes instructions.
   * *Output*: Enhanced knowledge graph artifact.
8. **Stage 8 — Validation & Quality Gate**:
   * *Input*: Enhanced knowledge graph and evidence bindings.
   * *Process*: Evaluates quality gates:
     * Evidence coverage threshold ($> 80\%$)
     * Unsupported claim rate threshold ($< 5\%$)
     * Schema conformance and completeness
   * If validation fails or unsupported claims exist, generates a `review_tasks` record and sets validation status to `NEEDS_REVIEW`. Otherwise marks `VALID`.
   * *Output*: Validation report artifact and `knowledge_packages` record.
9. **Stage 9 — Vector & Lexical Indexing**:
   * *Input*: Validated knowledge package items.
   * *Process*: Generates dense 1536-dimensional embeddings (`text-embedding-3-small`) for all items, formats normalized `search_text`, and writes to `embeddings` table with pgvector HNSW and TSVECTOR representations.
   * *Output*: Indexed `embeddings` records.
10. **Stage 10 — Publication**:
    * *Input*: Indexed knowledge package.
    * *Process*: Atomically promotes package status from `DRAFT` to `PUBLISHED`, increments package version, logs immutable `audit_events`, and makes the package instantly searchable via the MCP server and Control API.
    * *Output*: Published `knowledge_packages` entity.

---

## 5. Deterministic Idempotency & Concurrency Mechanics

Aegis enforces a strict zero-duplicate-execution guarantee across all 10 stages using deterministic SHA256 hashing and PostgreSQL transactional locks.

```
operation_key = SHA256(
    source_fingerprint + ":" +
    stage_name + ":" +
    stage_version + ":" +
    config_hash + ":" +
    provider + ":" +
    model + ":" +
    schema_version
)
```

```mermaid
sequenceDiagram
    autonumber
    participant W as Worker Daemon
    participant DB as PostgreSQL (idempotency_records)
    participant S3 as S3/MinIO Storage
    participant LLM as OpenAI Extractor

    W->>DB: Check operation_key in idempotency_records
    alt Record exists and status == COMPLETED
        DB-->>W: Return cached output_artifact_id
        W->>S3: Load immutable cached artifact
        W->>W: Short-circuit stage (0ms compute)
    else Record exists and lease is active (held by other worker)
        DB-->>W: Lease active (LeaseConflictError)
        W->>W: Reject or wait for lease expiration
    else Record does not exist or lease expired
        W->>DB: Acquire lease (worker_id, lease_expires_at = NOW + 300s)
        W->>LLM: Execute stage computation / LLM call
        W->>S3: Put content-addressed artifact (SHA256)
        W->>DB: Commit stage output, mark COMPLETED, release lease
    end
```

### Worker Leases and Automated Crash Recovery

* **Lease Duration**: Leases default to 5 minutes (`300s`).
* **Heartbeats**: Active workers send periodic heartbeats every `15s` to extend `lease_expires_at`.
* **Reconciler Daemon**: The `ReconcilerService` executes every `30s`:
  1. Identifies any `stage_runs` or `idempotency_records` where `status == RUNNING` and `lease_expires_at < NOW()`.
  2. Transitions orphaned stages to `FAILED_RETRYABLE`.
  3. Verifies that all registered artifacts exist in S3/MinIO; missing artifacts trigger automated cache invalidation and stage re-execution.

---

## 6. Hybrid Retrieval & Evidence-Aware Ranking Formula

Aegis uses a multi-signal score fusion algorithm combining dense vector semantics, lexical token matches, confidence estimations, evidence grounding verification, and package version seniority.

### Formal Ranking Formula

$$\text{Final Score}(q, k) = w_{\text{sem}} \cdot S_{\text{sem}}(q, k) + w_{\text{lex}} \cdot S_{\text{lex}}(q, k) + w_{\text{conf}} \cdot S_{\text{conf}}(k) + w_{\text{evid}} \cdot S_{\text{evid}}(k) + w_{\text{ver}} \cdot S_{\text{ver}}(k)$$

| Component | Default Weight | Description & Calculation |
| :--- | :---: | :--- |
| **$S_{\text{sem}}$ (Semantic Similarity)** | **0.45** | Cosine similarity between query embedding $\vec{v}_q$ and item embedding $\vec{v}_k$, normalized to $[0.0, 1.0]$: $\frac{\cos(\vec{v}_q, \vec{v}_k) + 1.0}{2.0}$. |
| **$S_{\text{lex}}$ (Lexical Match)** | **0.25** | Weighted token overlap against `title` (weight 2.0) and `search_text` body (weight 1.0). |
| **$S_{\text{conf}}$ (Model Confidence)** | **0.15** | Confidence score $[0.0, 1.0]$ emitted during extraction and validated by quality gates. |
| **$S_{\text{evid}}$ (Evidence Support)** | **0.10** | Evidence grounding factor: `SUPPORTED` with citations $\rightarrow 1.0$, `PARTIALLY_SUPPORTED` $\rightarrow 0.7$, unsupported $\rightarrow 0.0$. |
| **$S_{\text{ver}}$ (Version Seniority)** | **0.05** | Package iteration maturity factor: $\min(1.0, \frac{\text{version}}{3.0})$. |

### Evidence Citation Resolution

When search results are returned, Aegis automatically joins the candidate knowledge items to their corresponding `evidence` records, embedding exact start/end video seconds and contextual transcript snippets directly in the search payload.

---

## 7. Security Boundaries & Prompt Injection Defense

1. **Untrusted Data Plane**: All external video transcripts, caption tracks, video descriptions, and titles are treated strictly as untrusted user data. They are never interpolated directly into executable system prompts or evaluated as code.
2. **Structured Outputs & Schema Conformance**: All LLM interactions use OpenAI Structured Outputs with strict JSON Schemas. Prompt injection payloads embedded in transcripts cannot alter the output structure or force execution of arbitrary commands.
3. **Read-Only MCP Surface**: The Model Context Protocol server exposes strictly read-only tools (`search_knowledge`, `get_knowledge`, `get_evidence`, `search_sources`, `get_source`). No administrative, destructive, or write operations are accessible to connected AI agents.
4. **Secret Isolation**: Database credentials, S3 access keys, and OpenAI API tokens reside strictly in environment variables and are never stored in knowledge packages or database artifacts.
