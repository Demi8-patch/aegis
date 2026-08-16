# Aegis Persistence Architecture (Phase 1)

## Overview

Aegis uses PostgreSQL 18 with pgvector as its authoritative source of truth.
Workflow engines (such as LangGraph) do not own processing state; instead, all entity lifecycles, worker leases, idempotent operation identities, and published knowledge are strictly persisted to PostgreSQL.

## Entity Model (16 Core Tables)

1. **`sources`**: External content provenance (YouTube playlists, documents, URLs).
2. **`playlists`**: Playlist metadata and channel references.
3. **`playlist_memberships`**: Ordered mappings between playlists and videos.
4. **`videos`**: Logical video records with external IDs and availability status.
5. **`processing_runs`**: Orchestrated compilation runs per video fingerprint & version tuple.
6. **`stage_runs`**: Individual stage execution records tracking attempt count, leases, and artifacts.
7. **`artifacts`**: Immutable, content-addressed records linked to S3/MinIO storage.
8. **`evidence`**: Normalized snippets, transcripts, OCR, frames, and timestamps.
9. **`knowledge_packages`**: Versioned containers for validated knowledge outputs.
10. **`knowledge_items`**: Structured knowledge claims bound to supporting evidence IDs.
11. **`knowledge_relationships`**: Semantic relations between knowledge items.
12. **`embeddings`**: HNSW vector embeddings and full-text TSVECTOR representations.
13. **`idempotency_records`**: Deterministic operation identities preventing duplicate expensive operations.
14. **`review_tasks`**: Operator review queue for ambiguous or invalidated outputs.
15. **`pipeline_versions`**: Active and historical pipeline configurations and ranking weights.
16. **`audit_events`**: Immutable audit logs of all state transitions and reconciliation actions.

## Idempotency Algorithm

Every expensive operation generates a deterministic SHA256 key:
```
operation_key = SHA256(source_fingerprint + ":" + stage_name + ":" + stage_version + ":" + config_hash + ":" + provider + ":" + model + ":" + schema_version)
```

1. Look up `operation_key` in `idempotency_records`.
2. If `status == COMPLETED`, return cached output artifact immediately.
3. If active lease held by another worker, reject with `LeaseConflictError`.
4. If expired or new, acquire lease with 5-minute timeout.
5. Execute stage, store immutable artifact to S3, mark `COMPLETED`.

## Worker Leases and Recovery

- Leases default to 5 minutes (`300s`) and are refreshed every `15s` via heartbeats.
- The `ReconcilerService` continuously scans for expired leases and safely resets abandoned stages to `FAILED_RETRYABLE`.
