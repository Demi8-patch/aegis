"""Stage 1: Discover Stage - Playlist/video URL validation, discovery, and idempotent persistence."""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.playlist import PlaylistMembershipModel, PlaylistModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_database.repositories.playlist_repo import PlaylistRepository
from aegis_database.repositories.source_repo import SourceRepository
from aegis_database.repositories.video_repo import VideoRepository
from aegis_domain.enums import ArtifactType, SourceStatus, SourceType
from aegis_domain.value_objects import ContentHash
from aegis_providers.interfaces import SourceProvider
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class DiscoverResult:
    """Result of the discovery stage."""

    source_id: uuid.UUID
    playlist_id: uuid.UUID | None
    video_ids: list[uuid.UUID]
    artifact_id: uuid.UUID | None


class DiscoverStage:
    """Stage 1: Discovers media from external URLs and records them idempotently."""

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
        self.source_repo = SourceRepository(session)
        self.playlist_repo = PlaylistRepository(session)
        self.video_repo = VideoRepository(session)
        self.artifact_repo = ArtifactRepository(session)

    async def execute(
        self,
        url: str,
        source_type: SourceType = SourceType.YOUTUBE,
    ) -> DiscoverResult:
        """Discover playlist or video from URL and persist records idempotently."""
        is_playlist = "list=" in url or "/playlist" in url

        if is_playlist:
            return await self._discover_playlist(url, source_type)
        else:
            return await self._discover_video(url, source_type)

    async def _save_raw_artifact(
        self,
        data: dict[str, Any],
        artifact_type: ArtifactType = ArtifactType.RAW_METADATA,
    ) -> uuid.UUID:
        """Store raw JSON data as an immutable content-addressed artifact."""
        raw_bytes = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
        content_hash = ContentHash.from_bytes(raw_bytes).value

        # Check existing artifact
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
            mime_type="application/json",
        )

        artifact_model = ArtifactModel(
            id=uuid.uuid4(),
            artifact_type=artifact_type.value,
            content_hash=c_hash,
            storage_uri=storage_uri,
            mime_type="application/json",
            size_bytes=size_bytes,
            schema_version=self.schema_version,
            producer_stage="DISCOVER",
            created_at=datetime.now(UTC),
        )
        await self.artifact_repo.create(artifact_model)
        return artifact_model.id

    async def _discover_playlist(
        self,
        url: str,
        source_type: SourceType,
    ) -> DiscoverResult:
        """Discover and persist a playlist with all its member videos."""
        discovered_playlist = await self.source_provider.discover_playlist(url)
        artifact_id = await self._save_raw_artifact(discovered_playlist.raw_metadata)

        # 1. Get or create Source
        external_source_id = discovered_playlist.channel_id or "youtube"
        source = await self.source_repo.get_by_external_id(
            source_type=source_type,
            external_id=external_source_id,
        )
        if not source:
            source = SourceModel(
                id=uuid.uuid4(),
                source_type=source_type,
                external_id=external_source_id,
                url=url,
                title=discovered_playlist.channel_title or "YouTube Source",
                source_metadata=discovered_playlist.raw_metadata,
            )
            await self.source_repo.create(source)

        # 2. Get or create Playlist
        playlist_ext_id = discovered_playlist.external_playlist_id
        playlist = await self.playlist_repo.get_by_external_id(playlist_ext_id)
        if not playlist:
            playlist = PlaylistModel(
                id=uuid.uuid4(),
                source_id=source.id,
                external_playlist_id=playlist_ext_id,
                url=url,
                title=discovered_playlist.title,
                description=discovered_playlist.description,
                channel_id=discovered_playlist.channel_id,
                channel_title=discovered_playlist.channel_title,
                playlist_metadata=discovered_playlist.raw_metadata,
            )
            await self.playlist_repo.create(playlist)
        else:
            if discovered_playlist.title:
                playlist.title = discovered_playlist.title
            if discovered_playlist.description:
                playlist.description = discovered_playlist.description
            playlist.playlist_metadata = discovered_playlist.raw_metadata

        # 3. Create or update videos and memberships
        video_ids: list[uuid.UUID] = []
        for pos, vid in enumerate(discovered_playlist.videos):
            video = await self.video_repo.get_by_external_id(vid.external_video_id)
            if not video:
                video = VideoModel(
                    id=uuid.uuid4(),
                    source_id=source.id,
                    external_video_id=vid.external_video_id,
                    url=vid.url,
                    source_status=SourceStatus.AVAILABLE,
                    title=vid.title,
                    duration_seconds=vid.duration_seconds,
                    language=vid.language,
                    source_metadata=vid.raw_metadata,
                )
                await self.video_repo.create(video)
            else:
                if vid.title:
                    video.title = vid.title
                if vid.duration_seconds:
                    video.duration_seconds = vid.duration_seconds
                if vid.language:
                    video.language = vid.language

            video_ids.append(video.id)

            # Check membership
            stmt = select(PlaylistMembershipModel).where(
                PlaylistMembershipModel.playlist_id == playlist.id,
                PlaylistMembershipModel.video_id == video.id,
            )
            res = await self.session.execute(stmt)
            membership = res.scalar_one_or_none()
            if not membership:
                membership = PlaylistMembershipModel(
                    id=uuid.uuid4(),
                    playlist_id=playlist.id,
                    video_id=video.id,
                    position=pos,
                )
                self.session.add(membership)

        await self.session.commit()

        return DiscoverResult(
            source_id=source.id,
            playlist_id=playlist.id,
            video_ids=video_ids,
            artifact_id=artifact_id,
        )

    async def _discover_video(
        self,
        url: str,
        source_type: SourceType,
    ) -> DiscoverResult:
        """Discover and persist a single video."""
        discovered_video = await self.source_provider.discover_video(url)
        artifact_id = await self._save_raw_artifact(discovered_video.raw_metadata)

        external_source_id = "youtube"
        source = await self.source_repo.get_by_external_id(
            source_type=source_type,
            external_id=external_source_id,
        )
        if not source:
            source = SourceModel(
                id=uuid.uuid4(),
                source_type=source_type,
                external_id=external_source_id,
                url=url,
                title="YouTube Source",
                source_metadata=discovered_video.raw_metadata,
            )
            await self.source_repo.create(source)

        video = await self.video_repo.get_by_external_id(discovered_video.external_video_id)
        if not video:
            video = VideoModel(
                id=uuid.uuid4(),
                source_id=source.id,
                external_video_id=discovered_video.external_video_id,
                url=discovered_video.url,
                source_status=SourceStatus.AVAILABLE,
                title=discovered_video.title,
                duration_seconds=discovered_video.duration_seconds,
                language=discovered_video.language,
                source_metadata=discovered_video.raw_metadata,
            )
            await self.video_repo.create(video)
        else:
            if discovered_video.title:
                video.title = discovered_video.title
            if discovered_video.duration_seconds:
                video.duration_seconds = discovered_video.duration_seconds
            if discovered_video.language:
                video.language = discovered_video.language

        await self.session.commit()

        return DiscoverResult(
            source_id=source.id,
            playlist_id=None,
            video_ids=[video.id],
            artifact_id=artifact_id,
        )
