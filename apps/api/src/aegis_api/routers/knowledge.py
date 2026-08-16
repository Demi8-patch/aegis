"""Knowledge API Router."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_api.dependencies import get_db_session, get_retrieval_service
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import (
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
)
from aegis_database.repositories.knowledge_repo import (
    KnowledgeItemRepository,
    KnowledgePackageRepository,
)
from aegis_domain.enums import KnowledgePackageStatus
from aegis_retrieval.interfaces import RetrievalService, SearchQuery

router = APIRouter(prefix="/api/v1/knowledge", tags=["Knowledge"])


class KnowledgeSearchRequest(BaseModel):
    """Knowledge search request."""

    query: str
    limit: int = Field(10, ge=1, le=100)
    min_confidence: float = Field(0.0, ge=0.0, le=1.0)
    item_types: list[str] | None = None
    package_ids: list[uuid.UUID] | None = None


@router.post("/search")
async def search_knowledge_endpoint(
    request: KnowledgeSearchRequest,
    retrieval_service: Annotated[RetrievalService, Depends(get_retrieval_service)],
) -> dict[str, Any]:
    """Execute hybrid semantic + lexical search over published knowledge items."""
    query = SearchQuery(
        text=request.query,
        limit=request.limit,
        min_confidence=request.min_confidence,
        item_types=request.item_types,
        package_ids=request.package_ids,
    )
    res = await retrieval_service.search(query)
    return {
        "query": res.query,
        "total": res.total_found,
        "results": [
            {
                "knowledge_id": str(r.knowledge_id),
                "item_type": r.item_type,
                "title": r.title,
                "content": r.content,
                "confidence": r.confidence,
                "score": r.score,
                "evidence": [
                    {
                        "evidence_id": str(e.evidence_id),
                        "video_id": str(e.video_id),
                        "start_seconds": e.start_seconds,
                        "end_seconds": e.end_seconds,
                        "snippet": e.snippet,
                    }
                    for e in r.evidence
                ],
            }
            for r in res.results
        ],
    }


@router.get("/packages")
async def list_packages(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    video_id: uuid.UUID | None = None,
    status_filter: KnowledgePackageStatus | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List knowledge packages with optional filtering."""
    stmt = select(KnowledgePackageModel).order_by(KnowledgePackageModel.created_at.desc())
    if video_id is not None:
        stmt = stmt.where(KnowledgePackageModel.video_id == video_id)
    if status_filter is not None:
        stmt = stmt.where(KnowledgePackageModel.status == status_filter)

    stmt = stmt.limit(limit).offset(offset)
    res = await session.execute(stmt)
    packages = res.scalars().all()

    return [
        {
            "id": str(p.id),
            "video_id": str(p.video_id),
            "processing_run_id": str(p.processing_run_id),
            "package_version": p.package_version,
            "status": p.status.value if hasattr(p.status, "value") else str(p.status),
            "validation_status": p.validation_status.value
            if hasattr(p.validation_status, "value")
            else str(p.validation_status),
            "confidence": float(p.confidence) if p.confidence is not None else None,
            "pipeline_version": p.pipeline_version,
            "schema_version": p.schema_version,
            "summary": p.summary,
            "classification": p.classification,
            "published_at": p.published_at.isoformat() if p.published_at else None,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        }
        for p in packages
    ]


@router.get("/packages/{package_id}")
async def get_package_detail(
    package_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Get full package details with items and relationships."""
    repo = KnowledgePackageRepository(session)
    package = await repo.get_with_items(package_id)
    if not package:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KnowledgePackage {package_id} not found",
        )

    return {
        "id": str(package.id),
        "video_id": str(package.video_id),
        "processing_run_id": str(package.processing_run_id),
        "package_version": package.package_version,
        "status": package.status.value if hasattr(package.status, "value") else str(package.status),
        "validation_status": package.validation_status.value
        if hasattr(package.validation_status, "value")
        else str(package.validation_status),
        "confidence": float(package.confidence) if package.confidence is not None else None,
        "pipeline_version": package.pipeline_version,
        "schema_version": package.schema_version,
        "summary": package.summary,
        "classification": package.classification,
        "published_at": package.published_at.isoformat() if package.published_at else None,
        "created_at": package.created_at.isoformat() if package.created_at else None,
        "items": [
            {
                "id": str(i.id),
                "item_type": i.item_type.value
                if hasattr(i.item_type, "value")
                else str(i.item_type),
                "title": i.title,
                "content": i.content,
                "confidence": float(i.confidence) if i.confidence is not None else None,
                "evidence_support": i.evidence_support.value
                if hasattr(i.evidence_support, "value")
                else str(i.evidence_support),
                "evidence_ids": i.evidence_ids,
            }
            for i in package.items
        ],
        "relationships": [
            {
                "id": str(r.id),
                "source_item_id": str(r.source_item_id),
                "target_item_id": str(r.target_item_id),
                "relationship_type": r.relationship_type.value
                if hasattr(r.relationship_type, "value")
                else str(r.relationship_type),
                "confidence": float(r.confidence) if r.confidence is not None else None,
                "metadata": r.metadata_ if isinstance(r.metadata_, dict) else {},
            }
            for r in package.relationships
        ],
    }


@router.get("/items/{item_id}")
async def get_item_detail(
    item_id: uuid.UUID,
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> dict[str, Any]:
    """Get single knowledge item details with resolved evidence snippets."""
    repo = KnowledgeItemRepository(session)
    item = await repo.get_by_id(item_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"KnowledgeItem {item_id} not found",
        )

    # Fetch bound evidence
    evidence_list = []
    if item.evidence_ids:
        ev_uuids = []
        for eid in item.evidence_ids:
            try:
                ev_uuids.append(uuid.UUID(eid) if isinstance(eid, str) else eid)
            except (ValueError, TypeError):
                pass
        if ev_uuids:
            stmt_ev = select(EvidenceModel).where(EvidenceModel.id.in_(ev_uuids))
            ev_res = await session.execute(stmt_ev)
            for ev in ev_res.scalars().all():
                evidence_list.append(
                    {
                        "evidence_id": str(ev.id),
                        "video_id": str(ev.video_id),
                        "evidence_type": ev.evidence_type.value
                        if hasattr(ev.evidence_type, "value")
                        else str(ev.evidence_type),
                        "start_seconds": float(ev.start_seconds)
                        if ev.start_seconds is not None
                        else None,
                        "end_seconds": float(ev.end_seconds)
                        if ev.end_seconds is not None
                        else None,
                        "content": ev.content,
                        "confidence": float(ev.confidence) if ev.confidence is not None else None,
                    }
                )

    return {
        "id": str(item.id),
        "package_id": str(item.package_id),
        "item_type": item.item_type.value
        if hasattr(item.item_type, "value")
        else str(item.item_type),
        "title": item.title,
        "content": item.content,
        "confidence": float(item.confidence) if item.confidence is not None else None,
        "evidence_support": item.evidence_support.value
        if hasattr(item.evidence_support, "value")
        else str(item.evidence_support),
        "evidence_ids": item.evidence_ids,
        "evidence": evidence_list,
        "created_at": item.created_at.isoformat() if item.created_at else None,
    }


@router.get("/relationships")
async def list_relationships(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    package_id: uuid.UUID | None = None,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
) -> list[dict[str, Any]]:
    """List knowledge relationships."""
    stmt = select(KnowledgeRelationshipModel)
    if package_id is not None:
        stmt = stmt.where(KnowledgeRelationshipModel.package_id == package_id)

    stmt = stmt.limit(limit).offset(offset)
    res = await session.execute(stmt)
    relationships = res.scalars().all()

    return [
        {
            "id": str(r.id),
            "package_id": str(r.package_id),
            "source_item_id": str(r.source_item_id),
            "target_item_id": str(r.target_item_id),
            "relationship_type": r.relationship_type.value
            if hasattr(r.relationship_type, "value")
            else str(r.relationship_type),
            "confidence": float(r.confidence) if r.confidence is not None else None,
            "metadata": r.metadata_ if isinstance(r.metadata_, dict) else {},
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in relationships
    ]
