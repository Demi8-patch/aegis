"""Pure Python domain entities for Aegis.

Encapsulates all 16 core business entities. Zero external framework dependencies.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from aegis_domain.enums import (
    AuditEventType,
    EvalCaseSource,
    EvalFailureMode,
    EvidenceSupport,
    EvidenceType,
    IdempotencyStatus,
    KnowledgeItemType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    RelationshipType,
    ReviewTaskStatus,
    SourceStatus,
    SourceType,
    StageRunStatus,
    ValidationStatus,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass
class Source:
    """External source domain entity."""

    id: uuid.UUID
    source_type: SourceType
    external_id: str
    url: str
    title: str | None = None
    source_metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)


@dataclass
class Playlist:
    """Playlist domain entity."""

    id: uuid.UUID
    source_id: uuid.UUID
    external_playlist_id: str
    url: str
    title: str | None = None
    description: str | None = None
    channel_id: str | None = None
    channel_title: str | None = None
    playlist_metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)


@dataclass
class PlaylistMembership:
    """Many-to-many relationship between playlists and videos."""

    id: uuid.UUID
    playlist_id: uuid.UUID
    video_id: uuid.UUID
    position: int = 0
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class Video:
    """Video instructional source entity."""

    id: uuid.UUID
    source_id: uuid.UUID
    external_video_id: str
    url: str
    source_status: SourceStatus
    title: str | None = None
    published_at: datetime | None = None
    duration_seconds: int | None = None
    language: str | None = None
    source_metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)


@dataclass
class ProcessingRun:
    """Processing run orchestrating compilation for a video."""

    id: uuid.UUID
    video_id: uuid.UUID
    source_fingerprint: str
    pipeline_version: str
    schema_version: str
    status: ProcessingRunStatus = ProcessingRunStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_code: str | None = None
    error_detail: dict[str, Any] | None = None
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class StageRun:
    """Individual stage execution inside a processing run."""

    id: uuid.UUID
    processing_run_id: uuid.UUID
    stage_name: str
    stage_version: str
    status: StageRunStatus = StageRunStatus.PENDING
    attempt_count: int = 0
    worker_id: str | None = None
    lease_expires_at: datetime | None = None
    heartbeat_at: datetime | None = None
    input_artifact_ids: list[str] = field(default_factory=list)
    output_artifact_ids: list[str] = field(default_factory=list)
    error_code: str | None = None
    error_detail: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


@dataclass
class Artifact:
    """Immutable content-addressed artifact stored in object storage."""

    id: uuid.UUID
    artifact_type: str
    content_hash: str
    storage_uri: str
    mime_type: str
    size_bytes: int
    schema_version: str
    producer_stage: str
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class Evidence:
    """Evidence extracted from source media."""

    id: uuid.UUID
    video_id: uuid.UUID
    artifact_id: uuid.UUID
    evidence_type: EvidenceType
    start_seconds: float | None = None
    end_seconds: float | None = None
    content: str | None = None
    confidence: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class KnowledgePackage:
    """Versioned container of validated knowledge derived from a video."""

    id: uuid.UUID
    video_id: uuid.UUID
    processing_run_id: uuid.UUID
    source_fingerprint: str
    pipeline_version: str
    schema_version: str
    package_version: int = 1
    status: KnowledgePackageStatus = KnowledgePackageStatus.DRAFT
    validation_status: ValidationStatus = ValidationStatus.VALID
    confidence: float | None = None
    published_at: datetime | None = None
    summary: dict[str, Any] = field(default_factory=dict)
    classification: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class KnowledgeItem:
    """Structured knowledge claim/procedure/concept bound to evidence."""

    id: uuid.UUID
    package_id: uuid.UUID
    item_type: KnowledgeItemType
    title: str
    content: dict[str, Any]
    validation_status: ValidationStatus = ValidationStatus.VALID
    confidence: float | None = None
    evidence_ids: list[str] = field(default_factory=list)
    evidence_support: EvidenceSupport = EvidenceSupport.SUPPORTED
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class KnowledgeRelationship:
    """Semantic relationship linking two knowledge items."""

    id: uuid.UUID
    package_id: uuid.UUID
    source_item_id: uuid.UUID
    target_item_id: uuid.UUID
    relationship_type: RelationshipType
    confidence: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class Embedding:
    """Vector embedding and TSVECTOR for knowledge items."""

    id: uuid.UUID
    knowledge_item_id: uuid.UUID
    embedding_model: str
    embedding_version: str
    embedding: list[float] | None = None
    search_text: str | None = None
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class IdempotencyRecord:
    """Durable record of operation state and worker leases."""

    id: uuid.UUID
    operation_key: str
    stage_name: str
    stage_version: str
    source_fingerprint: str
    config_hash: str
    provider: str
    model: str
    schema_version: str
    status: IdempotencyStatus = IdempotencyStatus.ACTIVE
    worker_id: str | None = None
    lease_expires_at: datetime | None = None
    heartbeat_at: datetime | None = None
    result_artifact_id: uuid.UUID | None = None
    result_metadata: dict[str, Any] = field(default_factory=dict)
    attempt_count: int = 1
    error_code: str | None = None
    error_detail: dict[str, Any] | None = None
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)


@dataclass
class ReviewTask:
    """Human review task for ambiguous or invalidated compilation output."""

    id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    reason: str
    status: ReviewTaskStatus = ReviewTaskStatus.PENDING
    details: dict[str, Any] = field(default_factory=dict)
    reviewer_id: str | None = None
    resolution_notes: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)


@dataclass
class PipelineVersion:
    """Configuration and version tracking for reproducible compilation."""

    id: uuid.UUID
    pipeline_version: str
    schema_version: str
    config_hash: str
    configuration: dict[str, Any] = field(default_factory=dict)
    ranking_weights: dict[str, float] = field(
        default_factory=lambda: {
            "semantic": 0.45,
            "lexical": 0.25,
            "confidence": 0.15,
            "evidence_quality": 0.10,
            "version_relevance": 0.05,
        }
    )
    is_active: bool = True
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class AuditEvent:
    """Immutable audit trail of important system events."""

    id: uuid.UUID
    event_type: AuditEventType
    entity_type: str
    entity_id: uuid.UUID
    actor: str = "system"
    payload: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass
class EvalBenchmarkCase:
    """Evaluation benchmark test case for continuous testing & adaptive growth."""

    id: uuid.UUID
    query: str
    failure_mode: EvalFailureMode
    source_type: EvalCaseSource
    expected_top_item: str | None = None
    expected_evidence_keywords: list[str] = field(default_factory=list)
    min_confidence: float = 0.70
    min_recall_at_5: float = 1.0
    source_id: str | None = None
    video_id: str | None = None
    notes: str | None = None
    resolved: bool = False
    failure_count: int = 1
    created_at: datetime = field(default_factory=_utc_now)
    last_evaluated_at: datetime | None = None


@dataclass
class EvalSuiteResult:
    """Aggregated evaluation execution report."""

    id: uuid.UUID
    run_timestamp: datetime
    total_cases: int
    passed_cases: int
    failed_cases: int
    new_failures_captured: int
    recall_at_5: float
    precision_at_5: float
    evidence_hit_rate: float
    citation_correctness_rate: float
    unsupported_claim_rate: float
    suite_passed: bool
    details: list[dict[str, Any]] = field(default_factory=list)
