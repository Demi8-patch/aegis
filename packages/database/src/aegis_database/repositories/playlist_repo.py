"""Repository for Playlist and PlaylistMembership entities."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.playlist import (
    PlaylistMembershipModel,
    PlaylistModel,
)
from aegis_database.models.video import VideoModel
from aegis_database.repositories.base import BaseRepository


class PlaylistRepository(BaseRepository[PlaylistModel]):
    """Async repository for playlists."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(PlaylistModel, session)

    async def get_by_external_id(self, external_playlist_id: str) -> PlaylistModel | None:
        """Fetch playlist by external YouTube playlist ID."""
        stmt = select(PlaylistModel).where(
            PlaylistModel.external_playlist_id == external_playlist_id
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_source_id(self, source_id: uuid.UUID) -> Sequence[PlaylistModel]:
        """List playlists belonging to a source."""
        stmt = select(PlaylistModel).where(PlaylistModel.source_id == source_id)
        result = await self.session.execute(stmt)
        return result.scalars().all()


class PlaylistMembershipRepository(BaseRepository[PlaylistMembershipModel]):
    """Async repository for playlist memberships."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(PlaylistMembershipModel, session)

    async def get_membership(
        self, playlist_id: uuid.UUID, video_id: uuid.UUID
    ) -> PlaylistMembershipModel | None:
        """Fetch a specific playlist-video membership."""
        stmt = select(PlaylistMembershipModel).where(
            PlaylistMembershipModel.playlist_id == playlist_id,
            PlaylistMembershipModel.video_id == video_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_videos_for_playlist(
        self, playlist_id: uuid.UUID
    ) -> Sequence[tuple[PlaylistMembershipModel, VideoModel]]:
        """List videos in a playlist ordered by position."""
        stmt = (
            select(PlaylistMembershipModel, VideoModel)
            .join(VideoModel, PlaylistMembershipModel.video_id == VideoModel.id)
            .where(PlaylistMembershipModel.playlist_id == playlist_id)
            .order_by(PlaylistMembershipModel.position.asc())
        )
        result = await self.session.execute(stmt)
        return result.all()
