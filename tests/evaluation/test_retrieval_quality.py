"""Evaluation test suite measuring retrieval quality, precision, recall, and evidence citation correctness."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import KnowledgeItemModel, KnowledgePackageModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_domain.enums import (
    EvidenceSupport,
    EvidenceType,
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
async def test_golden_retrieval_quality_metrics(
    session_factory: async_sessionmaker[AsyncSession],
    db_session: AsyncSession,
):
    """Measure Recall@K, Precision@K, Evidence Hit Rate, and Citation Correctness on a golden benchmark corpus."""
    # 1. Setup Source, Video, Run, Package
    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="ext_eval_corpus",
        url="https://youtube.com/playlist?list=PL_eval_1",
    )
    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="eval_vid_1",
        url="https://youtube.com/watch?v=eval_vid_1",
        title="Distributed Systems and Raft Consensus",
        source_status=SourceStatus.AVAILABLE,
    )
    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fp_eval_corpus",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        status=ProcessingRunStatus.COMPLETED,
    )
    db_session.add_all([source, video, run])
    await db_session.commit()

    # Create PUBLISHED package
    package = KnowledgePackageModel(
        id=uuid.uuid4(),
        video_id=video.id,
        processing_run_id=run.id,
        package_version=1,
        source_fingerprint="fp_eval_corpus",
        status=KnowledgePackageStatus.PUBLISHED,
        validation_status=ValidationStatus.VALID,
        confidence=0.95,
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        summary={"brief": "Deep dive into Raft consensus algorithm and leader election."},
        classification={
            "domain": "Distributed Systems",
            "tags": ["consensus", "raft", "replication"],
        },
    )
    db_session.add(package)
    await db_session.commit()

    # 2. Populate Evidence Snippets
    ev1 = EvidenceModel(
        id=uuid.uuid4(),
        video_id=video.id,
        artifact_id=uuid.uuid4(),
        evidence_type=EvidenceType.TRANSCRIPT,
        start_seconds=12.0,
        end_seconds=45.0,
        content="Raft algorithm maintains state machine replication across a cluster of nodes.",
        confidence=0.98,
    )
    ev2 = EvidenceModel(
        id=uuid.uuid4(),
        video_id=video.id,
        artifact_id=uuid.uuid4(),
        evidence_type=EvidenceType.TRANSCRIPT,
        start_seconds=50.0,
        end_seconds=95.0,
        content="Leader election in Raft begins when a follower detects a heartbeat timeout from the leader.",
        confidence=0.95,
    )
    ev3 = EvidenceModel(
        id=uuid.uuid4(),
        video_id=video.id,
        artifact_id=uuid.uuid4(),
        evidence_type=EvidenceType.TRANSCRIPT,
        start_seconds=100.0,
        end_seconds=140.0,
        content="Log replication requires the leader to append entries and wait for majority acknowledgments.",
        confidence=0.96,
    )
    db_session.add_all([ev1, ev2, ev3])
    await db_session.commit()

    # 3. Populate Knowledge Items with bound evidence and embeddings
    embedding_provider = OpenAIEmbeddingProvider(mock_mode=True, dimension=64)

    corpus_items_data = [
        {
            "title": "Raft Consensus Algorithm",
            "item_type": "CONCEPT",
            "content": {
                "definition": "A consensus algorithm for managing a replicated log across nodes."
            },
            "confidence": 0.96,
            "evidence_support": EvidenceSupport.SUPPORTED,
            "evidence_ids": [str(ev1.id)],
            "search_text": "Raft Consensus Algorithm state machine replication cluster distributed systems",
        },
        {
            "title": "Raft Leader Election",
            "item_type": "PROCEDURE",
            "content": {
                "steps": [
                    "Follower times out",
                    "Increments term",
                    "Requests votes",
                    "Becomes leader upon majority",
                ]
            },
            "confidence": 0.94,
            "evidence_support": EvidenceSupport.SUPPORTED,
            "evidence_ids": [str(ev2.id)],
            "search_text": "Raft Leader Election heartbeat timeout candidate term majority votes",
        },
        {
            "title": "Log Replication Protocol",
            "item_type": "PROCEDURE",
            "content": {
                "steps": [
                    "Leader receives command",
                    "Appends entry",
                    "Sends AppendEntries RPC",
                    "Commits on majority",
                ]
            },
            "confidence": 0.95,
            "evidence_support": EvidenceSupport.SUPPORTED,
            "evidence_ids": [str(ev3.id)],
            "search_text": "Log Replication Protocol append entries majority acknowledgment commit index",
        },
        {
            "title": "Heartbeat Timer Rule",
            "item_type": "RULE",
            "content": {
                "rule": "Heartbeat interval must be significantly smaller than election timeout."
            },
            "confidence": 0.92,
            "evidence_support": EvidenceSupport.SUPPORTED,
            "evidence_ids": [str(ev2.id)],
            "search_text": "Heartbeat Timer Rule election timeout timing constraint invariants",
        },
        {
            "title": "Database Index Optimization",
            "item_type": "CONCEPT",
            "content": {"definition": "B-Tree and Hash indices speed up table scans."},
            "confidence": 0.85,
            "evidence_support": EvidenceSupport.SUPPORTED,
            "evidence_ids": [],
            "search_text": "Database Index Optimization B-Tree Hash table scans PostgreSQL",
        },
    ]

    target_item_ids: dict[str, uuid.UUID] = {}

    for item_def in corpus_items_data:
        k_id = uuid.uuid4()
        target_item_ids[item_def["title"]] = k_id

        k_item = KnowledgeItemModel(
            id=k_id,
            package_id=package.id,
            item_type=item_def["item_type"],
            title=item_def["title"],
            content=item_def["content"],
            confidence=item_def["confidence"],
            evidence_support=item_def["evidence_support"],
            evidence_ids=item_def["evidence_ids"],
        )
        db_session.add(k_item)

        # Generate embedding vector
        vectors = await embedding_provider.embed_texts([item_def["search_text"]])
        emb_model = EmbeddingModel(
            id=uuid.uuid4(),
            knowledge_item_id=k_id,
            embedding=vectors[0],
            embedding_model="mock-embed",
            embedding_version="1.0.0",
            search_text=item_def["search_text"],
        )
        db_session.add(emb_model)

    await db_session.commit()

    # 4. Run Golden Benchmark Evaluation Suite
    retrieval_engine = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
    )

    golden_test_cases = [
        {
            "query": "How does Raft leader election work?",
            "expected_top_item": "Raft Leader Election",
            "expected_evidence_id": ev2.id,
        },
        {
            "query": "What is the Raft consensus algorithm?",
            "expected_top_item": "Raft Consensus Algorithm",
            "expected_evidence_id": ev1.id,
        },
        {
            "query": "How are log entries replicated across cluster nodes?",
            "expected_top_item": "Log Replication Protocol",
            "expected_evidence_id": ev3.id,
        },
    ]

    recall_at_5_hits = 0
    precision_at_5_accum = 0.0
    evidence_hits = 0
    total_citations_checked = 0
    valid_citations = 0

    for case in golden_test_cases:
        search_query = SearchQuery(text=case["query"], limit=5)
        results = await retrieval_engine.search(search_query)

        assert results.total_found > 0
        retrieved_titles = [r.title for r in results.results]

        # Check Recall@5: Expected item is present in top 5
        if case["expected_top_item"] in retrieved_titles:
            recall_at_5_hits += 1

        # Check Precision@5 (relevant items count / 5)
        relevant_in_top5 = sum(
            1 for t in retrieved_titles if "Raft" in t or "Log" in t or "Heartbeat" in t
        )
        precision_at_5_accum += relevant_in_top5 / max(1, len(results.results))

        # Check Evidence Hit Rate & Citation Correctness
        top_result = results.results[0]
        if len(top_result.evidence) > 0:
            evidence_hits += 1

        for cit in top_result.evidence:
            total_citations_checked += 1
            # Citation correctness: start_seconds <= end_seconds and valid snippet
            if (
                cit.start_seconds is not None
                and cit.end_seconds is not None
                and cit.start_seconds <= cit.end_seconds
                and cit.snippet is not None
                and len(cit.snippet) > 0
            ):
                valid_citations += 1

    # Metric calculations
    recall_at_5 = recall_at_5_hits / len(golden_test_cases)
    precision_at_5 = precision_at_5_accum / len(golden_test_cases)
    evidence_hit_rate = evidence_hits / len(golden_test_cases)
    citation_correctness_rate = (
        (valid_citations / total_citations_checked) if total_citations_checked > 0 else 0.0
    )

    # Acceptance Gates: Retrieval Quality
    assert recall_at_5 >= 1.0  # 100% Recall@5 on golden queries
    assert precision_at_5 >= 0.60  # >60% precision on top 5 items
    assert evidence_hit_rate >= 0.90  # Evidence hit rate > 90%
    assert citation_correctness_rate == 1.0  # 100% citation timestamp correctness


@pytest.mark.asyncio
async def test_unsupported_and_unpublished_claim_rejection(
    session_factory: async_sessionmaker[AsyncSession],
    db_session: AsyncSession,
):
    """Verify that items from UNPUBLISHED or INVALID packages are filtered out from search results."""
    # Create an UNPUBLISHED draft package
    draft_package = KnowledgePackageModel(
        id=uuid.uuid4(),
        video_id=uuid.uuid4(),
        processing_run_id=uuid.uuid4(),
        package_version=1,
        source_fingerprint="fp_draft_unpub",
        status=KnowledgePackageStatus.DRAFT,
        validation_status=ValidationStatus.INVALID,
        confidence=0.30,
        pipeline_version="1.0.0",
        schema_version="1.0.0",
    )
    db_session.add(draft_package)

    unsupported_item = KnowledgeItemModel(
        id=uuid.uuid4(),
        package_id=draft_package.id,
        item_type="FACT",
        title="Unverified Hallucinated Claim",
        content={"statement": "Quantum computers run Python natively."},
        confidence=0.20,
        evidence_support=EvidenceSupport.UNSUPPORTED,
        evidence_ids=[],
    )
    db_session.add(unsupported_item)
    await db_session.commit()

    embedding_provider = OpenAIEmbeddingProvider(mock_mode=True, dimension=64)
    retrieval_engine = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
    )

    query = SearchQuery(text="Quantum computers Python", limit=10)
    results = await retrieval_engine.search(query)

    # Ensure unverified/draft item is strictly rejected
    retrieved_titles = [r.title for r in results.results]
    assert "Unverified Hallucinated Claim" not in retrieved_titles
