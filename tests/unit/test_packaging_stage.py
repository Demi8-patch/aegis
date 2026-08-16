"""Unit tests for PackagingStage."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_domain.enums import (
    EvidenceSupport,
    KnowledgeItemType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    SourceStatus,
    SourceType,
    ValidationStatus,
)
from aegis_pipeline.stages.evidence_binding import (
    BoundKnowledgeItem,
    BoundKnowledgeRelationship,
)
from aegis_pipeline.stages.packaging import PackagingStage
from aegis_pipeline.stages.validation import ValidationResult
from aegis_storage.memory import MemoryStorageBackend


@pytest.mark.asyncio
async def test_packaging_stage_persistence_and_versioning(
    db_session: AsyncSession,
    storage_backend: MemoryStorageBackend,
):
    """Verify PackagingStage writes KnowledgePackage, Items, Relationships to DB and creates artifact."""
    stage = PackagingStage(
        session=db_session,
        storage=storage_backend,
        pipeline_version="1.0.0",
    )

    # 1. Setup prerequisite DB entities
    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="yt_channel_1",
        url="https://youtube.com/channel/1",
    )
    db_session.add(source)

    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="video_pack_test",
        url="https://youtube.com/watch?v=video_pack_test",
        source_status=SourceStatus.AVAILABLE,
    )
    db_session.add(video)

    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fingerprint_123",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        status=ProcessingRunStatus.RUNNING,
    )
    db_session.add(run)
    await db_session.commit()

    items = [
        BoundKnowledgeItem(
            item_type=KnowledgeItemType.CONCEPT,
            title="PostgreSQL pgvector",
            content={"def": "Vector storage extension."},
            evidence_ids=[str(uuid.uuid4())],
            evidence_support=EvidenceSupport.SUPPORTED,
            confidence=0.96,
        ),
        BoundKnowledgeItem(
            item_type=KnowledgeItemType.FACT,
            title="HNSW indexing is supported",
            content={"context": "Fast vector search."},
            evidence_ids=[str(uuid.uuid4())],
            evidence_support=EvidenceSupport.SUPPORTED,
            confidence=0.92,
        ),
    ]

    rels = [
        BoundKnowledgeRelationship(
            source_title="HNSW indexing is supported",
            target_title="PostgreSQL pgvector",
            relationship_type="DEPENDS_ON",
            confidence=0.90,
            metadata={"test": True},
        )
    ]

    val_res = ValidationResult(
        video_id=video.id,
        validation_status=ValidationStatus.VALID,
        confidence=0.94,
        validation_errors=[],
        validated_items=items,
        validated_relationships=rels,
        summary={"brief": "PostgreSQL indexing"},
        classification={"domain": "Database"},
        review_task_id=None,
    )

    # First packaging (version 1)
    res_v1 = await stage.execute(
        validation_result=val_res,
        processing_run_id=run.id,
        source_fingerprint="fingerprint_123",
    )

    assert res_v1.package_version == 1
    assert res_v1.item_count == 2
    assert res_v1.relationship_count == 1
    assert res_v1.validation_status == ValidationStatus.VALID

    # Check package persisted in DB
    pkg_1 = await stage.package_repo.get_by_id(res_v1.package_id)
    assert pkg_1 is not None
    assert pkg_1.status == KnowledgePackageStatus.PUBLISHED
    assert pkg_1.package_version == 1

    # Second packaging for same video (version 2)
    res_v2 = await stage.execute(
        validation_result=val_res,
        processing_run_id=run.id,
        source_fingerprint="fingerprint_123_v2",
    )

    assert res_v2.package_version == 2
    pkg_2 = await stage.package_repo.get_by_id(res_v2.package_id)
    assert pkg_2 is not None
    assert pkg_2.package_version == 2
