"""Tests for the Aegis Self-Growing Evaluation Loop and Active Learning Registry."""

import tempfile
import uuid
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import KnowledgeItemModel, KnowledgePackageModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_domain.entities import EvalBenchmarkCase
from aegis_domain.enums import (
    EvalCaseSource,
    EvalFailureMode,
    EvidenceSupport,
    EvidenceType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    SourceStatus,
    SourceType,
    ValidationStatus,
)
from aegis_pipeline.eval_loop import EvalLoopEngine
from aegis_pipeline.eval_registry import EvalRegistry
from aegis_pipeline.stages.validation import ValidationResult
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_retrieval.engine import HybridRetrievalEngine


def test_eval_registry_seed_and_persistence():
    """Verify that EvalRegistry initializes with seeds and persists new records."""
    with tempfile.TemporaryDirectory() as tmpdir:
        dataset_path = Path(tmpdir) / "test_benchmarks.json"
        registry = EvalRegistry(dataset_path=dataset_path)

        assert registry.total_count >= 4
        assert dataset_path.exists()

        # Reload from disk
        reloaded = EvalRegistry(dataset_path=dataset_path)
        assert reloaded.total_count == registry.total_count


def test_eval_registry_growth_on_failure():
    """Verify that EvalRegistry grows when failures are recorded."""
    with tempfile.TemporaryDirectory() as tmpdir:
        dataset_path = Path(tmpdir) / "test_growth.json"
        registry = EvalRegistry(dataset_path=dataset_path)
        initial_count = registry.total_count

        case1, is_new1 = registry.record_failure(
            query="How to configure TLS certs?",
            failure_mode=EvalFailureMode.RETRIEVAL_MISS,
            notes="Missing documentation on TLS setup.",
        )
        assert is_new1 is True
        assert registry.total_count == initial_count + 1
        assert registry.failure_captured_count == 1
        assert case1.source_type == EvalCaseSource.CAPTURED_FAILURE
        assert case1.failure_count == 1

        # Recording the same failure again increments failure_count without duplicating
        case2, is_new2 = registry.record_failure(
            query="how to configure tls certs?",
            failure_mode=EvalFailureMode.RETRIEVAL_MISS,
            notes="Another failed query.",
        )
        assert is_new2 is False
        assert case2.id == case1.id
        assert case2.failure_count == 2
        assert registry.total_count == initial_count + 1


@pytest.mark.asyncio
async def test_eval_loop_engine_full_run(
    session_factory: async_sessionmaker[AsyncSession],
    db_session: AsyncSession,
):
    """Test executing the evaluation loop against a known knowledge base."""
    # 1. Setup Golden Knowledge Package
    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="eval_src",
        url="https://youtube.com/playlist?list=PL_test_eval",
    )
    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="eval_vid",
        url="https://youtube.com/watch?v=eval_vid",
        title="Raft Distributed Consensus",
        source_status=SourceStatus.AVAILABLE,
    )
    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fp_eval",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        status=ProcessingRunStatus.COMPLETED,
    )
    db_session.add_all([source, video, run])
    await db_session.flush()

    package = KnowledgePackageModel(
        id=uuid.uuid4(),
        video_id=video.id,
        processing_run_id=run.id,
        package_version=1,
        source_fingerprint="fp_eval",
        status=KnowledgePackageStatus.PUBLISHED,
        validation_status=ValidationStatus.VALID,
        confidence=0.95,
        pipeline_version="1.0.0",
        schema_version="1.0.0",
    )
    db_session.add(package)
    await db_session.flush()

    ev = EvidenceModel(
        id=uuid.uuid4(),
        video_id=video.id,
        artifact_id=uuid.uuid4(),
        evidence_type=EvidenceType.TRANSCRIPT,
        start_seconds=10.0,
        end_seconds=40.0,
        content="Leader election in Raft begins when a follower detects a heartbeat timeout from the leader.",
        confidence=0.98,
    )
    db_session.add(ev)
    await db_session.flush()

    k_id = uuid.uuid4()
    item = KnowledgeItemModel(
        id=k_id,
        package_id=package.id,
        item_type="PROCEDURE",
        title="Raft Leader Election",
        content={"steps": ["Follower times out", "Requests votes", "Becomes leader"]},
        confidence=0.95,
        evidence_support=EvidenceSupport.SUPPORTED,
        evidence_ids=[str(ev.id)],
    )
    db_session.add(item)

    embedding_provider = OpenAIEmbeddingProvider(mock_mode=True, dimension=64)
    vectors = await embedding_provider.embed_texts(
        ["Raft Leader Election heartbeat timeout candidate term votes"]
    )
    emb = EmbeddingModel(
        id=uuid.uuid4(),
        knowledge_item_id=k_id,
        embedding=vectors[0],
        embedding_model="mock-embed",
        embedding_version="1.0.0",
        search_text="Raft Leader Election heartbeat timeout candidate term votes",
    )
    db_session.add(emb)
    await db_session.commit()

    retrieval_service = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        registry = EvalRegistry(dataset_path=Path(tmpdir) / "eval.json")
        eval_engine = EvalLoopEngine(
            session_factory=session_factory,
            retrieval_service=retrieval_service,
            registry=registry,
        )

        test_cases = [
            EvalBenchmarkCase(
                id=uuid.uuid4(),
                query="How does Raft leader election work?",
                failure_mode=EvalFailureMode.RETRIEVAL_MISS,
                source_type=EvalCaseSource.GOLDEN_BENCHMARK,
                expected_top_item="Raft Leader Election",
                expected_evidence_keywords=["heartbeat timeout"],
                min_confidence=0.80,
            )
        ]

        result = await eval_engine.run_evaluation(cases=test_cases, auto_capture=True)

        assert result.total_cases == 1
        assert result.passed_cases == 1
        assert result.failed_cases == 0
        assert result.recall_at_5 == 1.0
        assert result.evidence_hit_rate == 1.0
        assert result.citation_correctness_rate == 1.0
        assert result.suite_passed is True


@pytest.mark.asyncio
async def test_eval_loop_auto_captures_failure(
    session_factory: async_sessionmaker[AsyncSession],
):
    """Verify that failing queries in the eval loop trigger automatic dataset growth."""
    embedding_provider = OpenAIEmbeddingProvider(mock_mode=True, dimension=64)
    retrieval_service = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        registry = EvalRegistry(dataset_path=Path(tmpdir) / "growth.json")
        initial_count = registry.total_count

        eval_engine = EvalLoopEngine(
            session_factory=session_factory,
            retrieval_service=retrieval_service,
            registry=registry,
        )

        # Execute query against empty DB -> guaranteed failure
        failing_cases = [
            EvalBenchmarkCase(
                id=uuid.uuid4(),
                query="Unindexed unknown concept query",
                failure_mode=EvalFailureMode.RETRIEVAL_MISS,
                source_type=EvalCaseSource.GOLDEN_BENCHMARK,
                expected_top_item="Expected Top Title",
            )
        ]

        result = await eval_engine.run_evaluation(cases=failing_cases, auto_capture=True)

        assert result.passed_cases == 0
        assert result.failed_cases == 1
        assert result.new_failures_captured == 1
        assert registry.total_count == initial_count + 1


def test_capture_validation_and_review_failures():
    """Verify hooks for capturing validation stage and human review rejections."""
    with tempfile.TemporaryDirectory() as tmpdir:
        registry = EvalRegistry(dataset_path=Path(tmpdir) / "hooks.json")
        eval_engine = EvalLoopEngine(
            session_factory=None,  # type: ignore
            retrieval_service=None,  # type: ignore
            registry=registry,
        )

        # 1. Pipeline Validation Failure Hook
        val_res = ValidationResult(
            video_id=uuid.uuid4(),
            validation_status=ValidationStatus.INVALID,
            confidence=0.25,
            validation_errors=[
                "Detected contradicted claim regarding Raft quorum.",
                "High unsupported rate.",
            ],
            validated_items=[],
            validated_relationships=[],
            summary={},
            classification={},
            review_task_id=uuid.uuid4(),
        )

        captured_val = eval_engine.capture_validation_failure(val_res)
        assert len(captured_val) == 2
        assert captured_val[0].failure_mode == EvalFailureMode.VALIDATION_REJECTION

        # 2. Human Review Rejection Hook
        rev_case = eval_engine.capture_review_rejection(
            entity_title="Unverified Fast Paxos Claim",
            rejection_reason="Contradicts primary source transcript.",
            video_id=str(val_res.video_id),
        )
        assert rev_case.source_type == EvalCaseSource.REVIEW_REJECTION
        assert rev_case.failure_mode == EvalFailureMode.UNSUPPORTED_CLAIM
