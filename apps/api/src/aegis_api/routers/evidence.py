"""Evidence API Router."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_api.dependencies import get_db_session
from aegis_database.models.video import VideoModel
from aegis_database.repositories.evidence_repo import EvidenceRepository

router = APIRouter(prefix="/api/v1/evidence", tags=["Evidence"])


@router.get("/{evidence_id}")
async def get_evidence_detail(
    evidence_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Get single evidence snippet detail with associated video."""
    repo = EvidenceRepository(session)
    ev = await repo.get_by_id(evidence_id)
    if not ev:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence {evidence_id} not found",
        )

    # Fetch video
    v_stmt = select(VideoModel).where(VideoModel.id == ev.video_id)
    v_res = await session.execute(v_stmt)
    video = v_res.scalar_one_or_none()

    return {
        "id": str(ev.id),
        "video_id": str(ev.video_id),
        "video_url": video.url if video else None,
        "video_title": video.title if video else None,
        "artifact_id": str(ev.artifact_id),
        "evidence_type": ev.evidence_type.value
        if hasattr(ev.evidence_type, "value")
        else str(ev.evidence_type),
        "start_seconds": float(ev.start_seconds) if ev.start_seconds is not None else None,
        "end_seconds": float(ev.end_seconds) if ev.end_seconds is not None else None,
        "content": ev.content,
        "confidence": float(ev.confidence) if ev.confidence is not None else None,
        "metadata": ev.metadata_ if isinstance(ev.metadata_, dict) else {},
        "created_at": ev.created_at.isoformat() if ev.created_at else None,
    }


@router.get("/video/{video_id}")
async def list_evidence_for_video(
    video_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List all extracted evidence records for a video ordered by start timestamp."""
    repo = EvidenceRepository(session)
    evidence_items = await repo.list_by_video_id(video_id=video_id, limit=limit, offset=offset)
    return [
        {
            "id": str(e.id),
            "video_id": str(e.video_id),
            "artifact_id": str(e.artifact_id),
            "evidence_type": e.evidence_type.value
            if hasattr(e.evidence_type, "value")
            else str(e.evidence_type),
            "start_seconds": float(e.start_seconds) if e.start_seconds is not None else None,
            "end_seconds": float(e.end_seconds) if e.end_seconds is not None else None,
            "content": e.content,
            "confidence": float(e.confidence) if e.confidence is not None else None,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in evidence_items
    ]
