"""Unit tests for HybridRetrievalEngine."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import KnowledgeItemModel, KnowledgePackageModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_domain.enums import (
    ArtifactType,
    EvidenceSupport,
    EvidenceType,
    KnowledgeItemType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    SourceStatus,
    SourceType,
    ValidationStatus,
)
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_retrieval.engine import HybridRetrievalEngine
from aegis_retrieval.interfaces import SearchQuery


@pytest.mark.asyncio
async def test_hybrid_retrieval_ranking_and_provenance(
    session_factory: async_sessionmaker[AsyncSession],
):
    """Verify hybrid retrieval ranks published items, respects score fusion weights, and attaches evidence."""
    provider = OpenAIEmbeddingProvider(mock_mode=True)
    engine = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=provider,
        semantic_weight=0.45,
        lexical_weight=0.25,
        confidence_weight=0.15,
        evidence_weight=0.10,
        version_weight=0.05,
    )

    async with session_factory() as session:
        # 1. Create source and video
        source = SourceModel(
            id=uuid.uuid4(),
            source_type=SourceType.YOUTUBE,
            external_id="yt_retrieval",
            url="https://youtube.com/channel/retrieval",
        )
        session.add(source)

        video = VideoModel(
            id=uuid.uuid4(),
            source_id=source.id,
            external_video_id="vid_retrieval_1",
            url="https://youtube.com/watch?v=vid_retrieval_1",
            title="PostgreSQL and Vector Search Masterclass",
            source_status=SourceStatus.AVAILABLE,
        )
        session.add(video)

        run = ProcessingRunModel(
            id=uuid.uuid4(),
            video_id=video.id,
            source_fingerprint="fp_ret_1",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            status=ProcessingRunStatus.COMPLETED,
        )
        session.add(run)

        # 2. Published package
        package = KnowledgePackageModel(
            id=uuid.uuid4(),
            video_id=video.id,
            processing_run_id=run.id,
            package_version=2,
            status=KnowledgePackageStatus.PUBLISHED,
            source_fingerprint="fp_ret_1",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            validation_status=ValidationStatus.VALID,
        )
        session.add(package)

        # 3. Create Evidence
        artifact = ArtifactModel(
            id=uuid.uuid4(),
            artifact_type=ArtifactType.TRANSCRIPT.value,
            content_hash="hash_ret_artifact",
            storage_uri="s3://bucket/hash_ret_artifact",
            mime_type="application/json",
            size_bytes=1024,
            schema_version="1.0.0",
            producer_stage="ACQUIRE",
        )
        session.add(artifact)

        ev1 = EvidenceModel(
            id=uuid.uuid4(),
            video_id=video.id,
            artifact_id=artifact.id,
            evidence_type=EvidenceType.TRANSCRIPT,
            start_seconds=120.5,
            end_seconds=145.0,
            content="HNSW indexes provide approximate nearest neighbor search with logarithmic query complexity.",
            confidence=0.98,
        )
        session.add(ev1)

        # 4. Create Knowledge Items
        # Item 1: Highly matching "HNSW index vector search"
        item1 = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=package.id,
            item_type=KnowledgeItemType.PROCEDURE,
            title="Create HNSW vector index in PostgreSQL",
            content={"steps": ["Install pgvector", "CREATE INDEX ... USING hnsw"]},
            confidence=0.96,
            evidence_ids=[str(ev1.id)],
            evidence_support=EvidenceSupport.SUPPORTED,
            validation_status=ValidationStatus.VALID,
        )
        session.add(item1)

        # Item 2: Less matching item
        item2 = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=package.id,
            item_type=KnowledgeItemType.CONCEPT,
            title="Relational Table Partitioning",
            content={"definition": "Splitting tables into partitions."},
            confidence=0.90,
            evidence_ids=[],
            evidence_support=EvidenceSupport.SUPPORTED,
            validation_status=ValidationStatus.VALID,
        )
        session.add(item2)

        # Calculate mock embeddings
        vectors = await provider.embed_texts(
            [
                "Create HNSW vector index in PostgreSQL Install pgvector CREATE INDEX",
                "Relational Table Partitioning Splitting tables into partitions",
            ]
        )

        emb1 = EmbeddingModel(
            id=uuid.uuid4(),
            knowledge_item_id=item1.id,
            embedding_model="text-embedding-3-small",
            embedding_version="1.0.0",
            embedding=vectors[0],
            search_text="Create HNSW vector index in PostgreSQL Install pgvector",
        )
        emb2 = EmbeddingModel(
            id=uuid.uuid4(),
            knowledge_item_id=item2.id,
            embedding_model="text-embedding-3-small",
            embedding_version="1.0.0",
            embedding=vectors[1],
            search_text="Relational Table Partitioning Splitting tables",
        )
        session.add_all([emb1, emb2])

        # 5. Draft / Unpublished Package (should be filtered out)
        draft_pkg = KnowledgePackageModel(
            id=uuid.uuid4(),
            video_id=video.id,
            processing_run_id=run.id,
            package_version=1,
            status=KnowledgePackageStatus.DRAFT,
            source_fingerprint="fp_draft",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            validation_status=ValidationStatus.VALID,
        )
        session.add(draft_pkg)
        draft_item = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=draft_pkg.id,
            item_type=KnowledgeItemType.FACT,
            title="Draft unindexed item",
            content={"statement": "Hidden from search"},
            confidence=0.99,
            validation_status=ValidationStatus.VALID,
        )
        session.add(draft_item)

        await session.commit()

    # Search with relevant query
    query = SearchQuery(text="HNSW vector index", limit=5, min_confidence=0.5)
    results = await engine.search(query)

    assert results.query == "HNSW vector index"
    assert results.total_found == 2  # Only 2 published items, draft item excluded
    assert len(results.results) == 2

    # Top result should be item1
    top_result = results.results[0]
    assert top_result.title == "Create HNSW vector index in PostgreSQL"
    assert top_result.item_type == "PROCEDURE"
    assert top_result.score > results.results[1].score
    assert len(top_result.evidence) == 1
    assert top_result.evidence[0].evidence_id == ev1.id
    assert top_result.evidence[0].start_seconds == 120.5
    assert top_result.evidence[0].end_seconds == 145.0
    assert "HNSW indexes" in (top_result.evidence[0].snippet or "")


@pytest.mark.asyncio
async def test_hybrid_retrieval_filtering(session_factory: async_sessionmaker[AsyncSession]):
    """Verify hybrid retrieval filters by item_types, min_confidence, and package_ids."""
    provider = OpenAIEmbeddingProvider(mock_mode=True)
    engine = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=provider,
    )

    async with session_factory() as session:
        source = SourceModel(
            id=uuid.uuid4(),
            source_type=SourceType.YOUTUBE,
            external_id="yt_filter_src",
            url="https://youtube.com/channel/filter",
        )
        session.add(source)

        video = VideoModel(
            id=uuid.uuid4(),
            source_id=source.id,
            external_video_id="vid_filter",
            url="https://youtube.com/watch?v=vid_filter",
            source_status=SourceStatus.AVAILABLE,
        )
        session.add(video)

        run = ProcessingRunModel(
            id=uuid.uuid4(),
            video_id=video.id,
            source_fingerprint="fp_filter",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            status=ProcessingRunStatus.COMPLETED,
        )
        session.add(run)

        pkg_a = KnowledgePackageModel(
            id=uuid.uuid4(),
            video_id=video.id,
            processing_run_id=run.id,
            package_version=1,
            status=KnowledgePackageStatus.PUBLISHED,
            source_fingerprint="fp_filter",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            validation_status=ValidationStatus.VALID,
        )
        pkg_b = KnowledgePackageModel(
            id=uuid.uuid4(),
            video_id=video.id,
            processing_run_id=run.id,
            package_version=1,
            status=KnowledgePackageStatus.PUBLISHED,
            source_fingerprint="fp_filter_b",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            validation_status=ValidationStatus.VALID,
        )
        session.add_all([pkg_a, pkg_b])

        item_concept = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=pkg_a.id,
            item_type=KnowledgeItemType.CONCEPT,
            title="Concept Alpha",
            content={"def": "Alpha definition"},
            confidence=0.90,
            validation_status=ValidationStatus.VALID,
        )
        item_fact = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=pkg_a.id,
            item_type=KnowledgeItemType.FACT,
            title="Fact Beta",
            content={"statement": "Beta statement"},
            confidence=0.40,  # Low confidence
            validation_status=ValidationStatus.VALID,
        )
        item_other_pkg = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=pkg_b.id,
            item_type=KnowledgeItemType.CONCEPT,
            title="Concept Gamma",
            content={"def": "Gamma definition"},
            confidence=0.85,
            validation_status=ValidationStatus.VALID,
        )
        session.add_all([item_concept, item_fact, item_other_pkg])
        await session.commit()

    # 1. Filter by item_types
    q1 = SearchQuery(text="Concept", item_types=["CONCEPT"], min_confidence=0.0)
    res1 = await engine.search(q1)
    assert all(r.item_type == "CONCEPT" for r in res1.results)
    assert len(res1.results) == 2

    # 2. Filter by min_confidence
    q2 = SearchQuery(text="Beta", min_confidence=0.5)
    res2 = await engine.search(q2)
    assert not any(r.title == "Fact Beta" for r in res2.results)

    # 3. Filter by package_ids
    q3 = SearchQuery(
        text="Concept", package_ids=[pkg_a.id], item_types=["CONCEPT"], min_confidence=0.0
    )
    res3 = await engine.search(q3)
    assert len(res3.results) == 1
    assert res3.results[0].title == "Concept Alpha"
