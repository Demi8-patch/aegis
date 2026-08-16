"""Repository for Video entities."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.video import VideoModel
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import SourceStatus


class VideoRepository(BaseRepository[VideoModel]):
    """Async repository for videos."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(VideoModel, session)

    async def get_by_external_id(self, external_video_id: str) -> VideoModel | None:
        """Fetch video by external YouTube ID."""
        stmt = select(VideoModel).where(VideoModel.external_video_id == external_video_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_source(
        self, source_id: uuid.UUID, limit: int = 100, offset: int = 0
    ) -> Sequence[VideoModel]:
        """List videos for a given source."""
        stmt = (
            select(VideoModel).where(VideoModel.source_id == source_id).limit(limit).offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_status(
        self, status: SourceStatus, limit: int = 100, offset: int = 0
    ) -> Sequence[VideoModel]:
        """List videos by source availability status."""
        stmt = (
            select(VideoModel).where(VideoModel.source_status == status).limit(limit).offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
