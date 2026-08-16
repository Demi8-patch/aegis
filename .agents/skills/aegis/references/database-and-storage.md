# Database Models & Storage Architecture Reference

Aegis uses PostgreSQL 18 with the `pgvector` extension as its single source of truth, combined with an S3/MinIO compatible object store for immutable, content-addressed artifacts.

---

## 1. Relational Database Schema (PostgreSQL 18 + pgvector)

Aegis defines 16 core tables managed via SQLAlchemy 2.0 Async and Alembic migrations:

### Core Tables Summary

| Table | Entity | Purpose |
|---|---|---|
| `sources` | `SourceModel` | Top-level ingestion sources (e.g. YouTube channel/URL). |
| `playlists` | `PlaylistModel` | Playlist metadata and channel identifiers. |
| `videos` | `VideoModel` | Video records, video duration, and external YouTube video IDs. |
| `pipeline_runs` | `PipelineRunModel` | Overall workflow execution instances. |
| `pipeline_stages` | `PipelineStageModel` | Execution state, leases, errors, and retry counters per stage. |
| `pipeline_versions`| `PipelineVersionModel`| Version definitions and configuration hashes. |
| `idempotency_keys` | `IdempotencyKeyModel` | Unique deterministic operation keys and execution status. |
| `worker_leases` | `WorkerLeaseModel` | Distributed worker locks and heartbeat timestamps. |
| `artifacts` | `ArtifactModel` | Content-addressed storage manifests, SHA256 hashes, S3 URIs. |
| `evidence` | `EvidenceModel` | Normalized transcript segments with start/end video seconds. |
| `knowledge_packages`| `KnowledgePackageModel`| Compiled knowledge package versions and publication states. |
| `knowledge_items` | `KnowledgeItemModel` | Individual structured items (Concepts, Procedures, Rules). |
| `knowledge_relationships`| `KnowledgeRelationshipModel` | Directed graph links between knowledge items. |
| `embeddings` | `EmbeddingModel` | 1536-dimensional vector embeddings with HNSW indexing. |
| `reviews` | `ReviewModel` | Operator review queue items for low-confidence claims. |
| `audit_logs` | `AuditLogModel` | Immutable operational audit trail for state changes. |

---

## 2. Vector Indexing & Hybrid Retrieval

### pgvector HNSW Indexing
Embeddings use the OpenAI `text-embedding-3-small` model (1536 dimensions) indexed via HNSW:

```sql
CREATE INDEX idx_embeddings_vector_hnsw 
ON embeddings 
USING hnsw (vector vector_cosine_ops) 
WITH (m = 16, ef_construction = 64);
```

### Full-Text Search
Knowledge item titles and content are indexed via PostgreSQL `tsvector`:

```sql
CREATE INDEX idx_knowledge_items_tsv 
ON knowledge_items 
USING gin (to_tsvector('english', title || ' ' || content));
```

---

## 3. Immutable Content-Addressed Storage (S3 / MinIO)

### Artifact Storage Layout
All artifacts are stored under their SHA256 content hash:

```text
s3://aegis-artifacts/
└── sha256/
    ├── ab/
    │   └── ab34c9...  # Raw JSON transcript artifact
    └── f1/
        └── f1920d...  # Intermediate extraction artifact
```

### Invariant
- Artifacts are **write-once, read-only**.
- No published knowledge package may reference an uncommitted or missing artifact.
