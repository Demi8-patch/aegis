"""Aegis Database Repositories."""

from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_database.repositories.audit_repo import AuditEventRepository
from aegis_database.repositories.base import BaseRepository
from aegis_database.repositories.embedding_repo import EmbeddingRepository
from aegis_database.repositories.evidence_repo import EvidenceRepository
from aegis_database.repositories.idempotency_repo import IdempotencyRepository
from aegis_database.repositories.knowledge_repo import (
    KnowledgeItemRepository,
    KnowledgePackageRepository,
    KnowledgeRelationshipRepository,
)
from aegis_database.repositories.pipeline_repo import PipelineVersionRepository
from aegis_database.repositories.playlist_repo import (
    PlaylistMembershipRepository,
    PlaylistRepository,
)
from aegis_database.repositories.review_repo import ReviewTaskRepository
from aegis_database.repositories.run_repo import ProcessingRunRepository
from aegis_database.repositories.source_repo import SourceRepository
from aegis_database.repositories.stage_repo import StageRunRepository
from aegis_database.repositories.video_repo import VideoRepository

__all__ = [
    "BaseRepository",
    "SourceRepository",
    "PlaylistRepository",
    "PlaylistMembershipRepository",
    "VideoRepository",
    "ProcessingRunRepository",
    "StageRunRepository",
    "ArtifactRepository",
    "EvidenceRepository",
    "KnowledgePackageRepository",
    "KnowledgeItemRepository",
    "KnowledgeRelationshipRepository",
    "EmbeddingRepository",
    "IdempotencyRepository",
    "ReviewTaskRepository",
    "PipelineVersionRepository",
    "AuditEventRepository",
]
