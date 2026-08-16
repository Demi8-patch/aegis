"""Unit tests for PublicationStage."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.audit import AuditEventModel
from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.knowledge import KnowledgeItemModel, KnowledgePackageModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_domain.enums import (
    ArtifactType,
    AuditEventType,
    EvidenceSupport,
    KnowledgeItemType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    SourceStatus,
    SourceType,
    ValidationStatus,
)
from aegis_domain.errors import PublicationGateError
from aegis_pipeline.stages.publication import PublicationStage
from aegis_storage.memory import MemoryStorageBackend


@pytest.mark.asyncio
async def test_publication_stage_gate_success(
    db_session: AsyncSession,
    storage_backend: MemoryStorageBackend,
):
    """Verify PublicationStage passes when VALID, artifacts exist, and embeddings exist."""
    stage = PublicationStage(
        session=db_session,
        storage=storage_backend,
    )

    # 1. Setup prerequisite entities
    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="yt_pub_src",
        url="https://youtube.com/channel/pub",
    )
    db_session.add(source)

    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="vid_pub_test",
        url="https://youtube.com/watch?v=vid_pub_test",
        source_status=SourceStatus.AVAILABLE,
    )
    db_session.add(video)

    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fp_pub_123",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        status=ProcessingRunStatus.RUNNING,
    )
    db_session.add(run)

    package = KnowledgePackageModel(
        id=uuid.uuid4(),
        video_id=video.id,
        processing_run_id=run.id,
        package_version=1,
        status=KnowledgePackageStatus.DRAFT,
        source_fingerprint="fp_pub_123",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        validation_status=ValidationStatus.VALID,
        summary={"brief": "Pub test"},
    )
    db_session.add(package)

    item = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=package.id,
        item_type=KnowledgeItemType.CONCEPT,
        title="Publication Gate",
        content={"definition": "Atomic barrier before knowledge is exposed to retrieval."},
        confidence=0.98,
        evidence_support=EvidenceSupport.SUPPORTED,
        validation_status=ValidationStatus.VALID,
    )
    db_session.add(item)

    # Store physical artifact
    data = b'{"package": "data"}'
    c_uri, c_hash, c_size = await storage_backend.store(data, mime_type="application/json")
    artifact = ArtifactModel(
        id=uuid.uuid4(),
        artifact_type=ArtifactType.KNOWLEDGE_PACKAGE.value,
        content_hash=c_hash,
        storage_uri=c_uri,
        mime_type="application/json",
        size_bytes=c_size,
        schema_version="1.0.0",
        producer_stage="PACKAGE",
    )
    db_session.add(artifact)

    # Add embedding for item
    emb = EmbeddingModel(
        id=uuid.uuid4(),
        knowledge_item_id=item.id,
        embedding_model="text-embedding-3-small",
        embedding_version="1.0.0",
        embedding=[0.1] * 1536,
        search_text="Publication Gate CONCEPT",
    )
    db_session.add(emb)
    await db_session.commit()

    # 2. Execute publication gate
    res = await stage.execute(package.id, strict=True)
    assert res.is_published is True
    assert res.status == KnowledgePackageStatus.PUBLISHED
    assert res.published_at is not None
    assert all(res.checks_passed.values())

    # 3. Check package is updated in DB
    pkg_db = await stage.package_repo.get_by_id(package.id)
    assert pkg_db is not None
    assert pkg_db.status == KnowledgePackageStatus.PUBLISHED
    assert pkg_db.published_at is not None

    # 4. Check audit event was recorded
    audit_stmt = select(AuditEventModel).where(
        AuditEventModel.entity_id == package.id,
        AuditEventModel.event_type == AuditEventType.PACKAGE_PUBLISHED,
    )
    audit_res = await db_session.execute(audit_stmt)
    audit_event = audit_res.scalar_one_or_none()
    assert audit_event is not None
    assert audit_event.actor == "pipeline"


@pytest.mark.asyncio
async def test_publication_stage_gate_fails_missing_embeddings(
    db_session: AsyncSession,
    storage_backend: MemoryStorageBackend,
):
    """Verify PublicationStage raises PublicationGateError when items lack embeddings."""
    stage = PublicationStage(
        session=db_session,
        storage=storage_backend,
    )

    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="yt_fail_src",
        url="https://youtube.com/channel/fail",
    )
    db_session.add(source)

    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="vid_fail_test",
        url="https://youtube.com/watch?v=vid_fail_test",
        source_status=SourceStatus.AVAILABLE,
    )
    db_session.add(video)

    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fp_fail_123",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        status=ProcessingRunStatus.RUNNING,
    )
    db_session.add(run)

    package = KnowledgePackageModel(
        id=uuid.uuid4(),
        video_id=video.id,
        processing_run_id=run.id,
        package_version=1,
        status=KnowledgePackageStatus.DRAFT,
        source_fingerprint="fp_fail_123",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        validation_status=ValidationStatus.VALID,
    )
    db_session.add(package)

    item = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=package.id,
        item_type=KnowledgeItemType.CONCEPT,
        title="Unindexed Concept",
        content={"definition": "No embedding created."},
        validation_status=ValidationStatus.VALID,
    )
    db_session.add(item)

    # Physical artifact stored
    data = b'{"package": "data"}'
    c_uri, c_hash, c_size = await storage_backend.store(data, mime_type="application/json")
    artifact = ArtifactModel(
        id=uuid.uuid4(),
        artifact_type=ArtifactType.KNOWLEDGE_PACKAGE.value,
        content_hash=c_hash,
        storage_uri=c_uri,
        mime_type="application/json",
        size_bytes=c_size,
        schema_version="1.0.0",
        producer_stage="PACKAGE",
    )
    db_session.add(artifact)
    await db_session.commit()

    # Publication gate should fail in strict mode
    with pytest.raises(PublicationGateError) as exc_info:
        await stage.execute(package.id, strict=True)

    assert "Publication gate failed" in str(exc_info.value)
    assert exc_info.value.details["checks"]["embeddings_exist"] is False

    # In non-strict mode, returns is_published=False
    res_non_strict = await stage.execute(package.id, strict=False)
    assert res_non_strict.is_published is False
    assert res_non_strict.status == KnowledgePackageStatus.DRAFT
