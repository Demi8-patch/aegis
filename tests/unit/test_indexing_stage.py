"""Unit tests for IndexingStage."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.knowledge import KnowledgeItemModel, KnowledgePackageModel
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
from aegis_pipeline.stages.indexing import IndexingStage, format_search_text
from aegis_providers.embedding import OpenAIEmbeddingProvider


@pytest.mark.asyncio
async def test_indexing_stage_success(db_session: AsyncSession):
    """Verify IndexingStage calculates and persists embeddings and search_text for all package items."""
    provider = OpenAIEmbeddingProvider(mock_mode=True)
    stage = IndexingStage(
        session=db_session,
        embedding_provider=provider,
        pipeline_version="1.0.0",
    )

    # 1. Setup prerequisite entities
    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="yt_idx_src",
        url="https://youtube.com/channel/idx",
    )
    db_session.add(source)

    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="vid_idx_test",
        url="https://youtube.com/watch?v=vid_idx_test",
        source_status=SourceStatus.AVAILABLE,
    )
    db_session.add(video)

    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fp_idx_123",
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
        source_fingerprint="fp_idx_123",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        validation_status=ValidationStatus.VALID,
    )
    db_session.add(package)

    item1 = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=package.id,
        item_type=KnowledgeItemType.CONCEPT,
        title="Vector Database",
        content={"definition": "Specialized DB storing embeddings."},
        confidence=0.95,
        evidence_support=EvidenceSupport.SUPPORTED,
        validation_status=ValidationStatus.VALID,
    )
    item2 = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=package.id,
        item_type=KnowledgeItemType.PROCEDURE,
        title="Configure HNSW Index",
        content={"steps": ["CREATE EXTENSION vector;", "CREATE INDEX ... USING hnsw;"]},
        confidence=0.92,
        evidence_support=EvidenceSupport.SUPPORTED,
        validation_status=ValidationStatus.VALID,
    )
    db_session.add_all([item1, item2])
    await db_session.commit()

    # 2. Execute indexing
    result = await stage.execute(package.id)
    assert result.package_id == package.id
    assert result.indexed_item_count == 2
    assert result.embedding_model == "text-embedding-3-small"

    # 3. Verify EmbeddingModel records
    stmt = select(EmbeddingModel).where(EmbeddingModel.knowledge_item_id.in_([item1.id, item2.id]))
    res = await db_session.execute(stmt)
    embeddings = res.scalars().all()
    assert len(embeddings) == 2

    for emb in embeddings:
        assert emb.embedding_model == "text-embedding-3-small"
        assert emb.embedding_version == "1.0.0"
        assert emb.embedding is not None
        assert len(emb.embedding) == 1536
        assert emb.search_text is not None


@pytest.mark.asyncio
async def test_indexing_stage_invalid_package_skipped(db_session: AsyncSession):
    """Verify IndexingStage skips indexing when package validation status is INVALID."""
    provider = OpenAIEmbeddingProvider(mock_mode=True)
    stage = IndexingStage(session=db_session, embedding_provider=provider)

    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="yt_inv_src",
        url="https://youtube.com/channel/inv",
    )
    db_session.add(source)
    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="vid_inv_test",
        url="https://youtube.com/watch?v=vid_inv_test",
        source_status=SourceStatus.AVAILABLE,
    )
    db_session.add(video)
    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fp_inv_123",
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
        source_fingerprint="fp_inv_123",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        validation_status=ValidationStatus.INVALID,
    )
    db_session.add(package)
    await db_session.commit()

    result = await stage.execute(package.id)
    assert result.indexed_item_count == 0


def test_format_search_text():
    """Verify format_search_text includes title, type, and dict/list content values."""
    item = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=uuid.uuid4(),
        item_type=KnowledgeItemType.PROCEDURE,
        title="Setup Docker Container",
        content={
            "description": "Run container in background",
            "steps": ["docker compose up -d", "docker compose logs"],
        },
    )
    text = format_search_text(item)
    assert "Setup Docker Container" in text
    assert "PROCEDURE" in text
    assert "Run container in background" in text
    assert "docker compose up -d" in text
