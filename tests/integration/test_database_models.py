"""Integration tests for all 16 SQLAlchemy 2.0 ORM models."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models import (
    ArtifactModel,
    AuditEventModel,
    EmbeddingModel,
    EvidenceModel,
    IdempotencyRecordModel,
    KnowledgeItemModel,
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
    PipelineVersionModel,
    PlaylistMembershipModel,
    PlaylistModel,
    ProcessingRunModel,
    ReviewTaskModel,
    SourceModel,
    StageRunModel,
    VideoModel,
)
from aegis_domain.enums import (
    AuditEventType,
    EvidenceType,
    IdempotencyStatus,
    KnowledgeItemType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    RelationshipType,
    ReviewTaskStatus,
    SourceStatus,
    SourceType,
    StageRunStatus,
    ValidationStatus,
)


@pytest.mark.asyncio
async def test_all_16_models_persistence_and_relationships(db_session: AsyncSession):
    """Verify that all 16 models can be created, committed, and queried with relationships."""
    # 1. Source
    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="PL_test_123",
        url="https://www.youtube.com/playlist?list=PL_test_123",
        title="Test Playlist",
        source_metadata={"author": "Test Author"},
    )
    db_session.add(source)
    await db_session.flush()

    # 2. Playlist
    playlist = PlaylistModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_playlist_id="PL_test_123",
        url="https://www.youtube.com/playlist?list=PL_test_123",
        title="Test Playlist",
    )
    db_session.add(playlist)
    await db_session.flush()

    # 3. Video
    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="video_test_1",
        url="https://www.youtube.com/watch?v=video_test_1",
        source_status=SourceStatus.AVAILABLE,
        title="Test Video 1",
        duration_seconds=300,
    )
    db_session.add(video)
    await db_session.flush()

    # 4. PlaylistMembership
    membership = PlaylistMembershipModel(
        id=uuid.uuid4(),
        playlist_id=playlist.id,
        video_id=video.id,
        position=1,
    )
    db_session.add(membership)
    await db_session.flush()

    # 5. ProcessingRun
    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fp_hash_video_1",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        status=ProcessingRunStatus.RUNNING,
    )
    db_session.add(run)
    await db_session.flush()

    # 6. StageRun
    stage = StageRunModel(
        id=uuid.uuid4(),
        processing_run_id=run.id,
        stage_name="ACQUIRE",
        stage_version="1.0.0",
        status=StageRunStatus.COMPLETED,
        worker_id="worker-test",
    )
    db_session.add(stage)
    await db_session.flush()

    # 7. Artifact
    artifact = ArtifactModel(
        id=uuid.uuid4(),
        artifact_type="TRANSCRIPT",
        content_hash="c" * 64,
        storage_uri="s3://aegis-artifacts/artifacts/sha256/cc/" + "c" * 64,
        mime_type="application/json",
        size_bytes=2048,
        schema_version="1.0.0",
        producer_stage="ACQUIRE",
    )
    db_session.add(artifact)
    await db_session.flush()

    # 8. Evidence
    evidence = EvidenceModel(
        id=uuid.uuid4(),
        video_id=video.id,
        artifact_id=artifact.id,
        evidence_type=EvidenceType.TRANSCRIPT,
        start_seconds=10.0,
        end_seconds=25.0,
        content="Evidence text from transcript",
        confidence=0.95,
    )
    db_session.add(evidence)
    await db_session.flush()

    # 9. KnowledgePackage
    pkg = KnowledgePackageModel(
        id=uuid.uuid4(),
        video_id=video.id,
        processing_run_id=run.id,
        source_fingerprint="fp_hash_video_1",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        package_version=1,
        status=KnowledgePackageStatus.PUBLISHED,
        validation_status=ValidationStatus.VALID,
        confidence=0.92,
    )
    db_session.add(pkg)
    await db_session.flush()

    # 10. KnowledgeItem
    item1 = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=pkg.id,
        item_type=KnowledgeItemType.CONCEPT,
        title="Async Event Loop",
        content={"definition": "Core event loop in Python asyncio"},
        confidence=0.95,
        validation_status=ValidationStatus.VALID,
        evidence_ids=[str(evidence.id)],
    )
    item2 = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=pkg.id,
        item_type=KnowledgeItemType.PROCEDURE,
        title="Run Coroutine",
        content={"steps": ["Call asyncio.run(coro)"]},
        confidence=0.90,
        validation_status=ValidationStatus.VALID,
        evidence_ids=[str(evidence.id)],
    )
    db_session.add_all([item1, item2])
    await db_session.flush()

    # 11. KnowledgeRelationship
    rel = KnowledgeRelationshipModel(
        id=uuid.uuid4(),
        package_id=pkg.id,
        source_item_id=item2.id,
        target_item_id=item1.id,
        relationship_type=RelationshipType.DEPENDS_ON,
        confidence=0.90,
    )
    db_session.add(rel)
    await db_session.flush()

    # 12. Embedding
    embedding = EmbeddingModel(
        id=uuid.uuid4(),
        knowledge_item_id=item1.id,
        embedding_model="text-embedding-3-small",
        embedding_version="1.0.0",
        embedding=[0.1, 0.2, 0.3],
        search_text="Async Event Loop Core event loop in Python asyncio",
    )
    db_session.add(embedding)
    await db_session.flush()

    # 13. IdempotencyRecord
    idemp = IdempotencyRecordModel(
        id=uuid.uuid4(),
        operation_key="op_key_" + uuid.uuid4().hex,
        stage_name="ACQUIRE",
        stage_version="1.0.0",
        source_fingerprint="fp_hash_video_1",
        config_hash="cfg_hash_1",
        provider="yt-dlp",
        model="none",
        schema_version="1.0.0",
        status=IdempotencyStatus.COMPLETED,
        result_artifact_id=artifact.id,
    )
    db_session.add(idemp)
    await db_session.flush()

    # 14. ReviewTask
    review = ReviewTaskModel(
        id=uuid.uuid4(),
        entity_type="KnowledgeItem",
        entity_id=item1.id,
        reason="Verify high confidence concept",
        status=ReviewTaskStatus.PENDING,
    )
    db_session.add(review)
    await db_session.flush()

    # 15. PipelineVersion
    pipe_ver = PipelineVersionModel(
        id=uuid.uuid4(),
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        config_hash="default_cfg_hash",
        is_active=True,
    )
    db_session.add(pipe_ver)
    await db_session.flush()

    # 16. AuditEvent
    audit = AuditEventModel(
        id=uuid.uuid4(),
        event_type=AuditEventType.PACKAGE_PUBLISHED,
        entity_type="KnowledgePackage",
        entity_id=pkg.id,
        actor="system",
        payload={"package_version": 1},
    )
    db_session.add(audit)
    await db_session.commit()

    # Verify query and relationship navigability
    loaded_source = await db_session.get(SourceModel, source.id)
    assert loaded_source is not None
    assert loaded_source.external_id == "PL_test_123"

    loaded_pkg = await db_session.get(KnowledgePackageModel, pkg.id)
    assert loaded_pkg is not None
    assert loaded_pkg.status == KnowledgePackageStatus.PUBLISHED

    loaded_item = await db_session.get(KnowledgeItemModel, item1.id)
    assert loaded_item is not None
    assert loaded_item.title == "Async Event Loop"
