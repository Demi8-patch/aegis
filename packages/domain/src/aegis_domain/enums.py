"""Domain enumerations for Aegis.

Pure Python standard library enums with zero external framework dependencies.
"""

from enum import StrEnum


class SourceType(StrEnum):
    """Supported input source types."""

    YOUTUBE = "youtube"
    DOCUMENT = "document"
    WEBPAGE = "webpage"


class SourceStatus(StrEnum):
    """Status classification for external source media."""

    AVAILABLE = "AVAILABLE"
    PRIVATE = "PRIVATE"
    DELETED = "DELETED"
    UNAVAILABLE = "UNAVAILABLE"
    AGE_RESTRICTED = "AGE_RESTRICTED"
    REGION_RESTRICTED = "REGION_RESTRICTED"
    NO_TRANSCRIPT = "NO_TRANSCRIPT"
    AUTH_REQUIRED = "AUTH_REQUIRED"
    QUOTA_EXCEEDED = "QUOTA_EXCEEDED"
    TEMPORARY_PROVIDER_FAILURE = "TEMPORARY_PROVIDER_FAILURE"
    PERMANENT_PROVIDER_FAILURE = "PERMANENT_PROVIDER_FAILURE"
    UNSUPPORTED = "UNSUPPORTED"


class ProcessingRunStatus(StrEnum):
    """Lifecycle status for a video processing run."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    FAILED_PERMANENT = "FAILED_PERMANENT"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    CANCELLED = "CANCELLED"


class StageRunStatus(StrEnum):
    """Lifecycle status for an individual stage run."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    FAILED_PERMANENT = "FAILED_PERMANENT"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    CANCELLED = "CANCELLED"


class PipelineStage(StrEnum):
    """Ordered pipeline processing stages."""

    DISCOVER = "DISCOVER"
    ACQUIRE = "ACQUIRE"
    FINGERPRINT = "FINGERPRINT"
    EXTRACT = "EXTRACT"
    CLASSIFY = "CLASSIFY"
    SEGMENT = "SEGMENT"
    STRUCTURE = "STRUCTURE"
    BIND_EVIDENCE = "BIND_EVIDENCE"
    ENHANCE = "ENHANCE"
    VALIDATE = "VALIDATE"
    INDEX = "INDEX"
    PUBLISH = "PUBLISH"


class ArtifactType(StrEnum):
    """Types of immutable artifacts."""

    RAW_METADATA = "RAW_METADATA"
    RAW_MEDIA = "RAW_MEDIA"
    TRANSCRIPT = "TRANSCRIPT"
    AUDIO_TRANSCRIPT = "AUDIO_TRANSCRIPT"
    OCR = "OCR"
    FRAME = "FRAME"
    SEGMENT_MAP = "SEGMENT_MAP"
    RAW_EXTRACTION = "RAW_EXTRACTION"
    NORMALIZED_EXTRACTION = "NORMALIZED_EXTRACTION"
    EVIDENCE_TIMELINE = "EVIDENCE_TIMELINE"
    KNOWLEDGE_PACKAGE = "KNOWLEDGE_PACKAGE"
    CUSTOM = "CUSTOM"


class EvidenceType(StrEnum):
    """Types of extracted source evidence."""

    TRANSCRIPT = "TRANSCRIPT"
    AUDIO_TRANSCRIPT = "AUDIO_TRANSCRIPT"
    OCR = "OCR"
    FRAME = "FRAME"
    CHAPTER = "CHAPTER"
    METADATA = "METADATA"


class EvidenceSupport(StrEnum):
    """Degree of grounding between knowledge claim and evidence."""

    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    UNSUPPORTED = "UNSUPPORTED"


class KnowledgePackageStatus(StrEnum):
    """Publication lifecycle of a knowledge package."""

    DRAFT = "DRAFT"
    VALIDATED = "VALIDATED"
    PUBLISHED = "PUBLISHED"
    ARCHIVED = "ARCHIVED"
    DEPRECATED = "DEPRECATED"


class KnowledgeItemType(StrEnum):
    """Taxonomy of structured knowledge items."""

    CONCEPT = "CONCEPT"
    FACT = "FACT"
    PROCEDURE = "PROCEDURE"
    RULE = "RULE"
    EXAMPLE = "EXAMPLE"
    PREREQUISITE = "PREREQUISITE"
    OUTCOME = "OUTCOME"
    RELATIONSHIP = "RELATIONSHIP"


class ValidationStatus(StrEnum):
    """Validation outcome for knowledge packages and items."""

    VALID = "VALID"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    INVALID = "INVALID"


class RelationshipType(StrEnum):
    """Semantic relationship types between knowledge items."""

    DEPENDS_ON = "DEPENDS_ON"
    PREREQUISITE_FOR = "PREREQUISITE_FOR"
    EXEMPLIFIES = "EXEMPLIFIES"
    CONTRADICTS = "CONTRADICTS"
    RELATES_TO = "RELATES_TO"
    DERIVED_FROM = "DERIVED_FROM"


class ReviewTaskStatus(StrEnum):
    """Status of human review queue tasks."""

    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    RESOLVED = "RESOLVED"


class IdempotencyStatus(StrEnum):
    """Status of an idempotency record / lease."""

    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    FAILED_RETRYABLE = "FAILED_RETRYABLE"
    FAILED_PERMANENT = "FAILED_PERMANENT"


class AuditEventType(StrEnum):
    """Audit log event types."""

    STAGE_STARTED = "STAGE_STARTED"
    STAGE_COMPLETED = "STAGE_COMPLETED"
    STAGE_FAILED = "STAGE_FAILED"
    PACKAGE_PUBLISHED = "PACKAGE_PUBLISHED"
    REVIEW_RESOLVED = "REVIEW_RESOLVED"
    LEASE_ACQUIRED = "LEASE_ACQUIRED"
    LEASE_EXTENDED = "LEASE_EXTENDED"
    RECONCILIATION_ACTION = "RECONCILIATION_ACTION"


class EvalFailureMode(StrEnum):
    """Failure modes captured by the self-growing eval loop."""

    RETRIEVAL_MISS = "RETRIEVAL_MISS"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"
    UNSUPPORTED_CLAIM = "UNSUPPORTED_CLAIM"
    CITATION_MISMATCH = "CITATION_MISMATCH"
    VALIDATION_REJECTION = "VALIDATION_REJECTION"
    PROMPT_INJECTION_DETECTED = "PROMPT_INJECTION_DETECTED"
    EMPTY_EXTRACTION = "EMPTY_EXTRACTION"
    CUSTOM = "CUSTOM"


class EvalCaseSource(StrEnum):
    """Source of an evaluation test case."""

    GOLDEN_BENCHMARK = "GOLDEN_BENCHMARK"
    CAPTURED_FAILURE = "CAPTURED_FAILURE"
    REVIEW_REJECTION = "REVIEW_REJECTION"
    SYNTHETIC = "SYNTHETIC"
