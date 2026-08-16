"""Playlists API Router."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aegis_api.dependencies import get_db_session, get_source_provider, get_storage
from aegis_database.models.playlist import PlaylistMembershipModel, PlaylistModel
from aegis_database.repositories.playlist_repo import PlaylistRepository
from aegis_domain.enums import SourceType
from aegis_pipeline.stages.discover import DiscoverStage
from aegis_providers.interfaces import SourceProvider
from aegis_storage.base import StorageBackend

router = APIRouter(prefix="/api/v1/playlists", tags=["Playlists"])


class DiscoverPlaylistRequest(BaseModel):
    """Request schema for discovering and importing a playlist."""

    url: str
    source_type: SourceType = SourceType.YOUTUBE


@router.post("/discover", status_code=status.HTTP_201_CREATED)
async def discover_playlist(
    request: DiscoverPlaylistRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    storage: Annotated[StorageBackend, Depends(get_storage)],
    source_provider: Annotated[SourceProvider, Depends(get_source_provider)],
) -> dict[str, Any]:
    """Discover a playlist from YouTube or external source and register all its videos."""
    stage = DiscoverStage(
        session=session,
        storage=storage,
        source_provider=source_provider,
    )
    try:
        result = await stage.execute(
            url=request.url,
            source_type=request.source_type,
        )
        return {
            "playlist_id": str(result.playlist_id),
            "source_id": str(result.source_id),
            "video_count": len(result.video_ids),
            "video_ids": [str(vid) for vid in result.video_ids],
            "raw_metadata_artifact_id": str(result.artifact_id) if result.artifact_id else None,
        }
    except Exception as ex:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to discover playlist: {ex}",
        ) from ex


@router.get("")
async def list_playlists(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List all imported playlists with pagination."""
    repo = PlaylistRepository(session)
    playlists = await repo.list_all(limit=limit, offset=offset)
    return [
        {
            "id": str(p.id),
            "source_id": str(p.source_id),
            "external_playlist_id": p.external_playlist_id,
            "url": p.url,
            "title": p.title,
            "description": p.description,
            "channel_title": p.channel_title,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }
        for p in playlists
    ]


@router.get("/{playlist_id}")
async def get_playlist_detail(
    playlist_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Get playlist details including member videos and ordering."""
    stmt = (
        select(PlaylistModel)
        .options(
            selectinload(PlaylistModel.memberships).selectinload(PlaylistMembershipModel.video)
        )
        .where(PlaylistModel.id == playlist_id)
    )
    res = await session.execute(stmt)
    playlist = res.scalar_one_or_none()
    if not playlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Playlist {playlist_id} not found",
        )

    videos = []
    for m in sorted(playlist.memberships, key=lambda x: x.position):
        if m.video:
            videos.append(
                {
                    "position": m.position,
                    "video_id": str(m.video.id),
                    "external_video_id": m.video.external_video_id,
                    "url": m.video.url,
                    "title": m.video.title,
                    "duration_seconds": m.video.duration_seconds,
                    "status": m.video.source_status.value
                    if hasattr(m.video.source_status, "value")
                    else str(m.video.source_status),
                }
            )

    return {
        "id": str(playlist.id),
        "source_id": str(playlist.source_id),
        "external_playlist_id": playlist.external_playlist_id,
        "url": playlist.url,
        "title": playlist.title,
        "description": playlist.description,
        "channel_title": playlist.channel_title,
        "video_count": len(videos),
        "created_at": playlist.created_at.isoformat() if playlist.created_at else None,
        "videos": videos,
    }
