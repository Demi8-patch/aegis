"""Integration test verifying full persistence lifecycle and data integrity."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models import (
    ArtifactModel,
    EvidenceModel,
    KnowledgeItemModel,
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
    ProcessingRunModel,
    SourceModel,
    StageRunModel,
    VideoModel,
)
from aegis_database.repositories import (
    KnowledgePackageRepository,
    ProcessingRunRepository,
    SourceRepository,
    VideoRepository,
)
from aegis_domain.enums import (
    EvidenceType,
    KnowledgeItemType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    RelationshipType,
    SourceStatus,
    SourceType,
    StageRunStatus,
    ValidationStatus,
)


@pytest.mark.asyncio
async def test_complete_knowledge_compilation_persistence_lifecycle(db_session: AsyncSession):
    """End-to-end integration test of the Phase 1 persistence layer."""
    src_repo = SourceRepository(db_session)
    vid_repo = VideoRepository(db_session)
    run_repo = ProcessingRunRepository(db_session)
    pkg_repo = KnowledgePackageRepository(db_session)

    # 1. Discover Source & Video
    source = await src_repo.create(
        SourceModel(
            id=uuid.uuid4(),
            source_type=SourceType.YOUTUBE,
            external_id="PL_advanced_python",
            url="https://youtube.com/playlist?list=PL_advanced_python",
            title="Advanced Python Internals",
        )
    )

    video = await vid_repo.create(
        VideoModel(
            id=uuid.uuid4(),
            source_id=source.id,
            external_video_id="py_internals_01",
            url="https://youtube.com/watch?v=py_internals_01",
            source_status=SourceStatus.AVAILABLE,
            title="CPython Memory Management",
            duration_seconds=1200,
        )
    )

    # 2. Ingestion Processing Run & Stage Runs
    run = await run_repo.create(
        ProcessingRunModel(
            id=uuid.uuid4(),
            video_id=video.id,
            source_fingerprint="fingerprint_cpython_01",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            status=ProcessingRunStatus.RUNNING,
        )
    )

    stage_acquire = StageRunModel(
        id=uuid.uuid4(),
        processing_run_id=run.id,
        stage_name="ACQUIRE",
        stage_version="1.0.0",
        status=StageRunStatus.COMPLETED,
        worker_id="worker-1",
    )
    db_session.add(stage_acquire)

    # 3. Artifact & Evidence
    artifact = ArtifactModel(
        id=uuid.uuid4(),
        artifact_type="TRANSCRIPT",
        content_hash="e" * 64,
        storage_uri="s3://aegis-artifacts/artifacts/sha256/ee/" + "e" * 64,
        mime_type="application/json",
        size_bytes=8192,
        schema_version="1.0.0",
        producer_stage="ACQUIRE",
    )
    db_session.add(artifact)
    await db_session.flush()

    evidence = EvidenceModel(
        id=uuid.uuid4(),
        video_id=video.id,
        artifact_id=artifact.id,
        evidence_type=EvidenceType.TRANSCRIPT,
        start_seconds=120.0,
        end_seconds=180.0,
        content="CPython utilizes reference counting combined with a generational cyclic garbage collector.",
        confidence=0.99,
    )
    db_session.add(evidence)
    await db_session.flush()

    # 4. Knowledge Package & Bound Items
    package = await pkg_repo.create(
        KnowledgePackageModel(
            id=uuid.uuid4(),
            video_id=video.id,
            processing_run_id=run.id,
            source_fingerprint="fingerprint_cpython_01",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            package_version=1,
            status=KnowledgePackageStatus.PUBLISHED,
            validation_status=ValidationStatus.VALID,
            confidence=0.96,
            summary={"purpose": "Explain memory management in CPython"},
        )
    )

    item1 = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=package.id,
        item_type=KnowledgeItemType.CONCEPT,
        title="Reference Counting in CPython",
        content={"mechanism": "PyObject ob_refcnt field tracking references"},
        confidence=0.98,
        validation_status=ValidationStatus.VALID,
        evidence_ids=[str(evidence.id)],
    )
    item2 = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=package.id,
        item_type=KnowledgeItemType.CONCEPT,
        title="Generational Cyclic GC",
        content={"generations": 3, "thresholds": [700, 10, 10]},
        confidence=0.95,
        validation_status=ValidationStatus.VALID,
        evidence_ids=[str(evidence.id)],
    )
    db_session.add_all([item1, item2])
    await db_session.flush()

    # 5. Relationship linking the concepts
    rel = KnowledgeRelationshipModel(
        id=uuid.uuid4(),
        package_id=package.id,
        source_item_id=item2.id,
        target_item_id=item1.id,
        relationship_type=RelationshipType.DEPENDS_ON,
        confidence=0.95,
    )
    db_session.add(rel)

    # 6. Mark Run completed
    run.status = ProcessingRunStatus.COMPLETED
    await db_session.commit()

    # 7. Query back package with full preloaded graph
    full_pkg = await pkg_repo.get_with_items(package.id)
    assert full_pkg is not None
    assert len(full_pkg.items) == 2
    assert len(full_pkg.relationships) == 1
    assert full_pkg.relationships[0].relationship_type == RelationshipType.DEPENDS_ON
