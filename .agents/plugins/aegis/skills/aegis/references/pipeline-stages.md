# Pipeline Stages & State Machine Reference

Aegis processes instructional content through a linear, 10-stage execution pipeline. Each stage is strictly typed, idempotent, and backed by lease-managed worker execution.

---

## 1. The 10 Pipeline Stages

| # | Stage Name | Purpose | Key Inputs | Key Outputs | Idempotency Inputs |
|---|---|---|---|---|---|
| 1 | **Discover** | Discovers playlist videos and metadata via yt-dlp. | Playlist URL | Video records in DB | `playlist_url`, `stage_version` |
| 2 | **Acquire** | Extracts video subtitles/audio transcript. | Video ID, URL | Raw transcript JSON artifact | `video_id`, `subtitles_hash` |
| 3 | **Evidence** | Normalizes transcript into timestamped evidence segments. | Transcript artifact | Segment list, Evidence records | `transcript_sha256`, `normalizer_ver` |
| 4 | **Segment** | Breaks normalized transcript into semantic topical chunks. | Evidence records | Semantic segments | `evidence_hash`, `segmenter_ver` |
| 5 | **Structure** | Extracts structured knowledge items (Concepts, Procedures, Rules). | Semantic segments | Knowledge draft entities | `segment_hash`, `model_name`, `prompt_ver` |
| 6 | **Bind Evidence**| Computes semantic similarity to bind claims to exact evidence IDs. | Knowledge items, Evidence | Item-to-evidence bindings | `knowledge_hash`, `evidence_hash` |
| 7 | **Enhance** | Deduplicates, formats, and structures relationships without hallucination. | Bound knowledge items | Normalized knowledge items & links | `bound_items_hash`, `enhancer_ver` |
| 8 | **Validate** | Verifies claim grounding, syntax, and confidence thresholds. | Enhanced package | Validation report (Pass/Fail) | `package_hash`, `rules_ver` |
| 9 | **Index** | Computes vector embeddings and updates PostgreSQL full-text search. | Validated package items | pgvector embeddings, TSVECTOR | `item_content_hash`, `embed_model` |
| 10 | **Publish** | Atomically marks knowledge package as `PUBLISHED` for MCP queries. | Indexed package | Published package status | `package_id`, `version` |

---

## 2. Deterministic Idempotency Key Computation

Every stage calculates an idempotency key prior to execution:

```python
operation_key = hashlib.sha256(
    f"{source_id}:{stage_name}:{pipeline_version}:{config_hash}:{provider_name}:{model_name}".encode(
        "utf-8"
    )
).hexdigest()
```

### Idempotency Rules
1. **DB Uniqueness**: If an `idempotency_keys` record already exists with status `COMPLETED`, the stage returns the cached artifact / DB entity immediately.
2. **In-Flight Protection**: If a stage is `IN_PROGRESS` and its worker lease is active, concurrent workers fail fast or wait.
3. **Expired Leases**: If a worker crashes, the `reconciler` recovers expired leases after the lease timeout (default: 300 seconds).

---

## 3. State Machine Transitions

Stage status progresses through the following lifecycle:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> IN_PROGRESS: Acquire Lease
    IN_PROGRESS --> COMPLETED: Stage Success
    IN_PROGRESS --> FAILED: Unrecoverable Error
    IN_PROGRESS --> RETRYABLE: Transient Error
    RETRYABLE --> IN_PROGRESS: Retry Attempt
    IN_PROGRESS --> RECOVERED: Lease Reconciled
    COMPLETED --> [*]
```

### Status Definitions
- `PENDING`: Scheduled for execution.
- `IN_PROGRESS`: Currently leased and executing by an active worker.
- `COMPLETED`: Execution succeeded; artifact saved and hashed.
- `FAILED`: Execution failed with a terminal error.
- `RETRYABLE`: Transient failure (network/rate-limit), eligible for exponential backoff retry.
- `NEEDS_REVIEW`: Triggered when validation score falls below required threshold, routing to Operator Console review queue.
