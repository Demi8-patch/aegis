"""Processing Runs API Router."""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

from aegis_api.dependencies import (
    get_db_session,
    get_embedding_provider,
    get_extractor,
    get_session_factory,
    get_source_provider,
    get_storage,
)
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.stage import StageRunModel
from aegis_database.repositories.run_repo import ProcessingRunRepository
from aegis_domain.enums import ProcessingRunStatus
from aegis_pipeline.stages.graph import AegisPipeline
from aegis_providers.interfaces import (
    EmbeddingProvider,
    KnowledgeExtractor,
    SourceProvider,
)
from aegis_storage.base import StorageBackend

router = APIRouter(prefix="/api/v1/runs", tags=["Runs"])


class TriggerRunRequest(BaseModel):
    """Request to trigger a pipeline processing run for a video."""

    video_id: uuid.UUID
    pipeline_version: str = "1.0.0"
    schema_version: str = "1.0.0"


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def trigger_run(
    request: TriggerRunRequest,
    session_factory: Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)],
    storage: Annotated[StorageBackend, Depends(get_storage)],
    source_provider: Annotated[SourceProvider, Depends(get_source_provider)],
    extractor: Annotated[KnowledgeExtractor, Depends(get_extractor)],
    embedding_provider: Annotated[EmbeddingProvider, Depends(get_embedding_provider)],
) -> dict[str, Any]:
    """Trigger end-to-end pipeline execution for a video."""
    pipeline = AegisPipeline(
        session_factory=session_factory,
        storage=storage,
        source_provider=source_provider,
        extractor=extractor,
        embedding_provider=embedding_provider,
        pipeline_version=request.pipeline_version,
        schema_version=request.schema_version,
    )
    result = await pipeline.process_video(request.video_id)
    return {
        "video_id": str(result.video_id),
        "processing_run_id": str(result.processing_run_id),
        "status": result.status.value if hasattr(result.status, "value") else str(result.status),
        "package_id": str(result.package_result.package_id) if result.package_result else None,
        "is_published": result.publication_result.is_published
        if result.publication_result
        else False,
        "error": result.error,
    }


@router.get("")
async def list_runs(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    video_id: uuid.UUID | None = None,
    status_filter: ProcessingRunStatus | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List processing runs with optional filtering."""
    stmt = select(ProcessingRunModel).order_by(ProcessingRunModel.created_at.desc())
    if video_id is not None:
        stmt = stmt.where(ProcessingRunModel.video_id == video_id)
    if status_filter is not None:
        stmt = stmt.where(ProcessingRunModel.status == status_filter)

    stmt = stmt.limit(limit).offset(offset)
    res = await session.execute(stmt)
    runs = res.scalars().all()

    return [
        {
            "id": str(r.id),
            "video_id": str(r.video_id),
            "pipeline_version": r.pipeline_version,
            "schema_version": r.schema_version,
            "status": r.status.value if hasattr(r.status, "value") else str(r.status),
            "started_at": r.started_at.isoformat() if r.started_at else None,
            "completed_at": r.completed_at.isoformat() if r.completed_at else None,
            "error_code": r.error_code,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in runs
    ]


@router.get("/{run_id}")
async def get_run_detail(
    run_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Get processing run details with stage run history."""
    stmt = (
        select(ProcessingRunModel)
        .options(selectinload(ProcessingRunModel.stage_runs))
        .where(ProcessingRunModel.id == run_id)
    )
    res = await session.execute(stmt)
    run = res.scalar_one_or_none()
    if not run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Processing run {run_id} not found",
        )

    return {
        "id": str(run.id),
        "video_id": str(run.video_id),
        "source_fingerprint": run.source_fingerprint,
        "pipeline_version": run.pipeline_version,
        "schema_version": run.schema_version,
        "status": run.status.value if hasattr(run.status, "value") else str(run.status),
        "started_at": run.started_at.isoformat() if run.started_at else None,
        "completed_at": run.completed_at.isoformat() if run.completed_at else None,
        "error_code": run.error_code,
        "error_detail": run.error_detail,
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "stage_runs": [
            {
                "id": str(s.id),
                "stage_name": s.stage_name,
                "stage_version": s.stage_version,
                "status": s.status.value if hasattr(s.status, "value") else str(s.status),
                "attempt_count": s.attempt_count,
                "worker_id": s.worker_id,
                "started_at": s.started_at.isoformat() if s.started_at else None,
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
                "error_code": s.error_code,
            }
            for s in sorted(
                run.stage_runs,
                key=lambda x: x.started_at or datetime.min.replace(tzinfo=UTC),
            )
        ],
    }


@router.get("/{run_id}/stages")
async def get_run_stages(
    run_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> list[dict[str, Any]]:
    """List all stage executions for a specific run."""
    stmt = (
        select(StageRunModel)
        .where(StageRunModel.processing_run_id == run_id)
        .order_by(StageRunModel.started_at.asc().nulls_first())
    )
    res = await session.execute(stmt)
    stages = res.scalars().all()
    return [
        {
            "id": str(s.id),
            "stage_name": s.stage_name,
            "stage_version": s.stage_version,
            "status": s.status.value if hasattr(s.status, "value") else str(s.status),
            "attempt_count": s.attempt_count,
            "worker_id": s.worker_id,
            "started_at": s.started_at.isoformat() if s.started_at else None,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            "error_code": s.error_code,
            "error_detail": s.error_detail,
        }
        for s in stages
    ]


@router.post("/{run_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_run(
    run_id: uuid.UUID,
    session_factory: Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)],
    storage: Annotated[StorageBackend, Depends(get_storage)],
    source_provider: Annotated[SourceProvider, Depends(get_source_provider)],
    extractor: Annotated[KnowledgeExtractor, Depends(get_extractor)],
    embedding_provider: Annotated[EmbeddingProvider, Depends(get_embedding_provider)],
) -> dict[str, Any]:
    """Retry a failed or pending processing run."""
    async with session_factory() as session:
        repo = ProcessingRunRepository(session)
        run = await repo.get_by_id(run_id)
        if not run:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Processing run {run_id} not found",
            )
        video_id = run.video_id
        pipeline_version = run.pipeline_version
        schema_version = run.schema_version

    pipeline = AegisPipeline(
        session_factory=session_factory,
        storage=storage,
        source_provider=source_provider,
        extractor=extractor,
        embedding_provider=embedding_provider,
        pipeline_version=pipeline_version,
        schema_version=schema_version,
    )
    result = await pipeline.process_video(video_id)
    return {
        "video_id": str(result.video_id),
        "processing_run_id": str(result.processing_run_id),
        "status": result.status.value if hasattr(result.status, "value") else str(result.status),
        "package_id": str(result.package_result.package_id) if result.package_result else None,
        "is_published": result.publication_result.is_published
        if result.publication_result
        else False,
        "error": result.error,
    }
