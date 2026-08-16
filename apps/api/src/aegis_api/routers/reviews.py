"""Review Tasks API Router."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_api.dependencies import get_db_session
from aegis_database.models.review import ReviewTaskModel
from aegis_database.repositories.review_repo import ReviewTaskRepository
from aegis_domain.enums import ReviewTaskStatus

router = APIRouter(prefix="/api/v1/reviews", tags=["Reviews"])


class ResolveReviewTaskRequest(BaseModel):
    """Request schema for resolving a review task."""

    decision: ReviewTaskStatus  # APPROVED or REJECTED or RESOLVED
    reviewer_id: str
    resolution_notes: str | None = None


@router.get("")
async def list_reviews(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    status_filter: ReviewTaskStatus | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List review tasks with optional status filtering."""
    stmt = select(ReviewTaskModel).order_by(ReviewTaskModel.created_at.asc())
    if status_filter is not None:
        stmt = stmt.where(ReviewTaskModel.status == status_filter)

    stmt = stmt.limit(limit).offset(offset)
    res = await session.execute(stmt)
    tasks = res.scalars().all()

    return [
        {
            "id": str(t.id),
            "entity_type": t.entity_type,
            "entity_id": str(t.entity_id),
            "reason": t.reason,
            "details": t.details,
            "status": t.status.value if hasattr(t.status, "value") else str(t.status),
            "reviewer_id": t.reviewer_id,
            "resolution_notes": t.resolution_notes,
            "resolved_at": t.resolved_at.isoformat() if t.resolved_at else None,
            "created_at": t.created_at.isoformat() if t.created_at else None,
            "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        }
        for t in tasks
    ]


@router.get("/{task_id}")
async def get_review_detail(
    task_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Get single review task details."""
    repo = ReviewTaskRepository(session)
    task = await repo.get_by_id(task_id)
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ReviewTask {task_id} not found",
        )

    return {
        "id": str(task.id),
        "entity_type": task.entity_type,
        "entity_id": str(task.entity_id),
        "reason": task.reason,
        "details": task.details,
        "status": task.status.value if hasattr(task.status, "value") else str(task.status),
        "reviewer_id": task.reviewer_id,
        "resolution_notes": task.resolution_notes,
        "resolved_at": task.resolved_at.isoformat() if task.resolved_at else None,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


@router.post("/{task_id}/resolve")
async def resolve_review_task(
    task_id: uuid.UUID,
    request: ResolveReviewTaskRequest,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Resolve a review task by accepting (APPROVED) or rejecting (REJECTED) with notes."""
    repo = ReviewTaskRepository(session)
    task = await repo.resolve_task(
        task_id=task_id,
        status=request.decision,
        reviewer_id=request.reviewer_id,
        resolution_notes=request.resolution_notes,
    )
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ReviewTask {task_id} not found",
        )
    await session.commit()

    return {
        "id": str(task.id),
        "status": task.status.value if hasattr(task.status, "value") else str(task.status),
        "reviewer_id": task.reviewer_id,
        "resolution_notes": task.resolution_notes,
        "resolved_at": task.resolved_at.isoformat() if task.resolved_at else None,
    }
