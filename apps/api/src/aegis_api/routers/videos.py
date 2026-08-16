"""Videos API Router."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_api.dependencies import get_db_session
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import KnowledgePackageModel
from aegis_database.models.playlist import PlaylistMembershipModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.video import VideoModel
from aegis_database.repositories.video_repo import VideoRepository
from aegis_domain.enums import SourceStatus

router = APIRouter(prefix="/api/v1/videos", tags=["Videos"])


@router.get("")
async def list_videos(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    playlist_id: uuid.UUID | None = None,
    status_filter: SourceStatus | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List videos with optional filtering by playlist or status."""
    stmt = select(VideoModel)
    if playlist_id is not None:
        stmt = (
            stmt.join(PlaylistMembershipModel, PlaylistMembershipModel.video_id == VideoModel.id)
            .where(PlaylistMembershipModel.playlist_id == playlist_id)
            .order_by(PlaylistMembershipModel.position.asc())
        )
    else:
        stmt = stmt.order_by(VideoModel.created_at.desc())

    if status_filter is not None:
        stmt = stmt.where(VideoModel.source_status == status_filter)

    stmt = stmt.limit(limit).offset(offset)
    res = await session.execute(stmt)
    videos = res.scalars().all()

    return [
        {
            "id": str(v.id),
            "source_id": str(v.source_id),
            "external_video_id": v.external_video_id,
            "url": v.url,
            "title": v.title,
            "duration_seconds": v.duration_seconds,
            "status": v.source_status.value
            if hasattr(v.source_status, "value")
            else str(v.source_status),
            "published_at": v.published_at.isoformat() if v.published_at else None,
            "created_at": v.created_at.isoformat() if v.created_at else None,
        }
        for v in videos
    ]


@router.get("/{video_id}")
async def get_video_detail(
    video_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Get video details, processing run history, and published knowledge packages."""
    repo = VideoRepository(session)
    video = await repo.get_by_id(video_id)
    if not video:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Video {video_id} not found",
        )

    # Fetch runs
    run_stmt = (
        select(ProcessingRunModel)
        .where(ProcessingRunModel.video_id == video_id)
        .order_by(ProcessingRunModel.created_at.desc())
    )
    run_res = await session.execute(run_stmt)
    runs = run_res.scalars().all()

    # Fetch packages
    pkg_stmt = (
        select(KnowledgePackageModel)
        .where(KnowledgePackageModel.video_id == video_id)
        .order_by(KnowledgePackageModel.package_version.desc())
    )
    pkg_res = await session.execute(pkg_stmt)
    packages = pkg_res.scalars().all()

    return {
        "id": str(video.id),
        "source_id": str(video.source_id),
        "external_video_id": video.external_video_id,
        "url": video.url,
        "title": video.title,
        "duration_seconds": video.duration_seconds,
        "language": video.language,
        "status": video.source_status.value
        if hasattr(video.source_status, "value")
        else str(video.source_status),
        "source_metadata": video.source_metadata,
        "published_at": video.published_at.isoformat() if video.published_at else None,
        "created_at": video.created_at.isoformat() if video.created_at else None,
        "processing_runs": [
            {
                "run_id": str(r.id),
                "pipeline_version": r.pipeline_version,
                "status": r.status.value if hasattr(r.status, "value") else str(r.status),
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None,
                "error_code": r.error_code,
            }
            for r in runs
        ],
        "packages": [
            {
                "package_id": str(p.id),
                "version": p.package_version,
                "status": p.status.value if hasattr(p.status, "value") else str(p.status),
                "validation_status": p.validation_status.value
                if hasattr(p.validation_status, "value")
                else str(p.validation_status),
                "confidence": float(p.confidence) if p.confidence is not None else None,
                "published_at": p.published_at.isoformat() if p.published_at else None,
            }
            for p in packages
        ],
    }


@router.get("/{video_id}/timeline")
async def get_video_timeline(
    video_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[dict[str, Any]]:
    """Get the full chronological evidence timeline for a video."""
    stmt = (
        select(EvidenceModel)
        .where(EvidenceModel.video_id == video_id)
        .order_by(EvidenceModel.start_seconds.asc().nulls_first())
    )
    res = await session.execute(stmt)
    evidence_items = res.scalars().all()

    return [
        {
            "id": str(e.id),
            "evidence_type": e.evidence_type.value
            if hasattr(e.evidence_type, "value")
            else str(e.evidence_type),
            "start_seconds": float(e.start_seconds) if e.start_seconds is not None else None,
            "end_seconds": float(e.end_seconds) if e.end_seconds is not None else None,
            "content": e.content,
            "confidence": float(e.confidence) if e.confidence is not None else None,
            "metadata": e.metadata_ if isinstance(e.metadata_, dict) else {},
        }
        for e in evidence_items
    ]
