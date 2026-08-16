"""Stage 2: Acquire Stage - Metadata, captions, thumbnail, and chapters acquisition."""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_database.repositories.video_repo import VideoRepository
from aegis_domain.enums import ArtifactType, SourceStatus
from aegis_domain.errors import EntityNotFoundError
from aegis_domain.value_objects import ContentHash
from aegis_providers.error_classifier import SourceErrorClassifier
from aegis_providers.interfaces import SourceProvider
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class AcquireResult:
    """Result of the acquisition stage."""

    video_id: uuid.UUID
    transcript_artifact_id: uuid.UUID
    metadata_artifact_id: uuid.UUID
    captions_data: dict[str, Any]
    metadata: dict[str, Any]


class AcquireStage:
    """Stage 2: Acquires raw captions, chapters, and metadata for a video."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
        source_provider: SourceProvider,
        schema_version: str = "1.0.0",
    ) -> None:
        self.session = session
        self.storage = storage
        self.source_provider = source_provider
        self.schema_version = schema_version
        self.video_repo = VideoRepository(session)
        self.artifact_repo = ArtifactRepository(session)

    async def _save_artifact(
        self,
        data: Any,
        artifact_type: ArtifactType,
        mime_type: str = "application/json",
    ) -> uuid.UUID:
        """Store payload as an immutable content-addressed artifact."""
        if isinstance(data, (dict, list)):
            raw_bytes = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
        elif isinstance(data, str):
            raw_bytes = data.encode("utf-8")
        else:
            raw_bytes = bytes(data)

        content_hash = ContentHash.from_bytes(raw_bytes).value

        existing = await self.artifact_repo.get_by_content_hash(
            artifact_type=artifact_type.value,
            content_hash=content_hash,
            schema_version=self.schema_version,
        )
        if existing:
            return existing.id

        storage_uri, c_hash, size_bytes = await self.storage.store(
            data=raw_bytes,
            content_hash=content_hash,
            mime_type=mime_type,
        )

        artifact_model = ArtifactModel(
            id=uuid.uuid4(),
            artifact_type=artifact_type.value,
            content_hash=c_hash,
            storage_uri=storage_uri,
            mime_type=mime_type,
            size_bytes=size_bytes,
            schema_version=self.schema_version,
            producer_stage="ACQUIRE",
            created_at=datetime.now(UTC),
        )
        await self.artifact_repo.create(artifact_model)
        return artifact_model.id

    async def execute(self, video_id: uuid.UUID) -> AcquireResult:
        """Acquire captions and metadata for a video."""
        video = await self.video_repo.get_by_id(video_id)
        if not video:
            raise EntityNotFoundError(entity_type="Video", entity_id=str(video_id))

        try:
            captions_data = await self.source_provider.acquire_captions(video.url)
        except Exception as ex:
            failure_status = SourceErrorClassifier.classify(ex)
            video.source_status = failure_status
            await self.session.commit()
            logger.error(
                f"Acquisition failed for video {video_id} ({video.url}): {ex} (status={failure_status})"
            )
            raise

        # Save captions artifact
        transcript_artifact_id = await self._save_artifact(
            data=captions_data,
            artifact_type=ArtifactType.TRANSCRIPT,
            mime_type="application/json",
        )

        # Discover or enrich video metadata
        try:
            discovered_video = await self.source_provider.discover_video(video.url)
            metadata_dict = discovered_video.raw_metadata or {}
            if discovered_video.title:
                video.title = discovered_video.title
            if discovered_video.duration_seconds:
                video.duration_seconds = discovered_video.duration_seconds
            if discovered_video.language:
                video.language = discovered_video.language
            video.source_status = SourceStatus.AVAILABLE
        except Exception as ex:
            logger.warning(f"Failed to fetch enriched video metadata for {video_id}: {ex}")
            metadata_dict = captions_data.get("raw_metadata", {})

        # Save metadata artifact
        metadata_artifact_id = await self._save_artifact(
            data=metadata_dict,
            artifact_type=ArtifactType.RAW_METADATA,
            mime_type="application/json",
        )

        video.source_metadata = metadata_dict
        await self.session.commit()

        return AcquireResult(
            video_id=video_id,
            transcript_artifact_id=transcript_artifact_id,
            metadata_artifact_id=metadata_artifact_id,
            captions_data=captions_data,
            metadata=metadata_dict,
        )
