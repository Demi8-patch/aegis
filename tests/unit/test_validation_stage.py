"""Unit tests for ValidationStage."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_domain.enums import EvidenceSupport, KnowledgeItemType, ValidationStatus
from aegis_pipeline.stages.enhancement import EnhancementResult
from aegis_pipeline.stages.evidence_binding import (
    BoundKnowledgeItem,
    BoundKnowledgeRelationship,
)
from aegis_pipeline.stages.validation import ValidationStage


@pytest.mark.asyncio
async def test_validation_valid_package(db_session: AsyncSession):
    """Verify clean items result in VALID status with no review tasks."""
    stage = ValidationStage(session=db_session, min_supported_ratio=0.60)

    items = [
        BoundKnowledgeItem(
            item_type=KnowledgeItemType.CONCEPT,
            title="Idempotency Engine",
            content={"def": "Provides once-and-only-once execution guarantee."},
            evidence_ids=[str(uuid.uuid4())],
            evidence_support=EvidenceSupport.SUPPORTED,
            confidence=0.95,
        ),
        BoundKnowledgeItem(
            item_type=KnowledgeItemType.FACT,
            title="PostgreSQL 18 is Primary Datastore",
            content={"context": "Source of truth."},
            evidence_ids=[str(uuid.uuid4())],
            evidence_support=EvidenceSupport.SUPPORTED,
            confidence=0.92,
        ),
    ]
    rels = [
        BoundKnowledgeRelationship(
            source_title="Idempotency Engine",
            target_title="PostgreSQL 18 is Primary Datastore",
            relationship_type="DEPENDS_ON",
            confidence=0.9,
            metadata={},
        )
    ]

    enhancement_res = EnhancementResult(
        video_id=uuid.uuid4(),
        enhanced_items=items,
        enhanced_relationships=rels,
        summary={"brief": "Architecture overview"},
        classification={"domain": "Database"},
        dropped_unsupported_count=0,
    )

    val_res = await stage.execute(enhancement_res)
    assert val_res.validation_status == ValidationStatus.VALID
    assert val_res.confidence >= 0.85
    assert len(val_res.validation_errors) == 0
    assert val_res.review_task_id is None


@pytest.mark.asyncio
async def test_validation_needs_review_creates_review_task(db_session: AsyncSession):
    """Verify poorly supported claims trigger NEEDS_REVIEW and create a ReviewTask in DB."""
    stage = ValidationStage(session=db_session, min_supported_ratio=0.80)
    video_id = uuid.uuid4()

    items = [
        BoundKnowledgeItem(
            item_type=KnowledgeItemType.CONCEPT,
            title="Weakly Grounded Concept",
            content={"def": "Unverified definition"},
            evidence_ids=[],
            evidence_support=EvidenceSupport.UNSUPPORTED,
            confidence=0.3,
        ),
    ]

    enhancement_res = EnhancementResult(
        video_id=video_id,
        enhanced_items=items,
        enhanced_relationships=[],
        summary={"brief": "Weak compilation"},
        classification={"domain": "Test"},
        dropped_unsupported_count=0,
    )

    val_res = await stage.execute(enhancement_res)
    assert val_res.validation_status in (ValidationStatus.NEEDS_REVIEW, ValidationStatus.INVALID)
    assert val_res.review_task_id is not None

    # Verify task in DB
    task = await stage.review_repo.get_by_id(val_res.review_task_id)
    assert task is not None
    assert task.entity_id == video_id
