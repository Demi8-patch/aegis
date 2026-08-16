#!/usr/bin/env python3
"""Aegis Self-Growing Evaluation Loop CLI.

Executes continuous retrieval & grounding evaluation, calculates quality metrics,
and dynamically captures failure cases to expand regression coverage.
"""

import argparse
import asyncio
import sys
import uuid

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
from aegis_pipeline.eval_loop import EvalLoopEngine
from aegis_pipeline.eval_registry import EvalRegistry
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_retrieval.engine import HybridRetrievalEngine


async def seed_mock_eval_corpus(
    session: AsyncSession, embedding_provider: OpenAIEmbeddingProvider
) -> None:
    """Seed benchmark evaluation corpus if database is fresh."""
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
    session.add_all([source, video, run])
    await session.flush()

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
        classification={"domain": "Distributed Systems", "tags": ["consensus", "raft"]},
    )
    session.add(package)
    await session.flush()

    # Evidence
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
    session.add_all([ev1, ev2, ev3])
    await session.flush()

    # Knowledge Items
    items_data = [
        {
            "title": "Raft Consensus Algorithm",
            "item_type": "CONCEPT",
            "content": {"definition": "A consensus algorithm for replicated logs."},
            "confidence": 0.96,
            "evidence_support": EvidenceSupport.SUPPORTED,
            "evidence_ids": [str(ev1.id)],
            "search_text": "Raft Consensus Algorithm state machine replication cluster distributed systems",
        },
        {
            "title": "Raft Leader Election",
            "item_type": "PROCEDURE",
            "content": {
                "steps": ["Follower times out", "Increments term", "Becomes leader upon majority"]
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
                "steps": ["Leader appends entry", "Sends AppendEntries RPC", "Commits on majority"]
            },
            "confidence": 0.95,
            "evidence_support": EvidenceSupport.SUPPORTED,
            "evidence_ids": [str(ev3.id)],
            "search_text": "Log Replication Protocol append entries majority acknowledgment commit index",
        },
        {
            "title": "Heartbeat Timer Rule",
            "item_type": "RULE",
            "content": {"rule": "Heartbeat interval must be smaller than election timeout."},
            "confidence": 0.92,
            "evidence_support": EvidenceSupport.SUPPORTED,
            "evidence_ids": [str(ev2.id)],
            "search_text": "Heartbeat Timer Rule election timeout timing constraint invariants",
        },
    ]

    for item in items_data:
        k_id = uuid.uuid4()
        k_item = KnowledgeItemModel(
            id=k_id,
            package_id=package.id,
            item_type=item["item_type"],
            title=item["title"],
            content=item["content"],
            confidence=item["confidence"],
            evidence_support=item["evidence_support"],
            evidence_ids=item["evidence_ids"],
        )
        session.add(k_item)

        vectors = await embedding_provider.embed_texts([item["search_text"]])
        emb = EmbeddingModel(
            id=uuid.uuid4(),
            knowledge_item_id=k_id,
            embedding=vectors[0],
            embedding_model="mock-embed",
            embedding_version="1.0.0",
            search_text=item["search_text"],
        )
        session.add(emb)

    await session.commit()


async def main() -> int:
    parser = argparse.ArgumentParser(description="Aegis Self-Growing Evaluation Loop CLI")
    parser.add_argument(
        "--dataset",
        type=str,
        default="infra/eval_dataset/eval_benchmarks.json",
        help="Path to JSON eval benchmark dataset",
    )
    parser.add_argument(
        "--list-cases", action="store_true", help="List all registered evaluation cases and exit"
    )
    parser.add_argument(
        "--record-failure",
        type=str,
        help="Simulate/record an external failure query into the dataset",
    )
    parser.add_argument(
        "--failure-mode",
        type=str,
        default="RETRIEVAL_MISS",
        help="Failure mode for --record-failure",
    )
    parser.add_argument(
        "--mock-db",
        action="store_true",
        default=True,
        help="Use in-memory database with benchmark corpus",
    )
    args = parser.parse_args()

    registry = EvalRegistry(dataset_path=args.dataset)

    if args.record_failure:
        case, is_new = registry.record_failure(
            query=args.record_failure,
            failure_mode=args.failure_mode,
            notes="Manually injected failure from CLI.",
        )
        status_str = "NEW CASE ADDED" if is_new else "UPDATED EXISTING CASE"
        print(f"[{status_str}] Eval dataset grew! Total cases: {registry.total_count}")
        print(f"Case ID: {case.id} | Query: '{case.query}' | Mode: {case.failure_mode.value}")
        return 0

    if args.list_cases:
        print(
            f"Registered Evaluation Cases ({registry.total_count} total, {registry.failure_captured_count} captured):"
        )
        for i, c in enumerate(registry.list_cases(), 1):
            resolved_mark = "[RESOLVED]" if c.resolved else "[ACTIVE]"
            print(
                f" {i}. {resolved_mark} [{c.source_type.value}] ({c.failure_mode.value}) {c.query}"
            )
            if c.expected_top_item:
                print(f"    Expected: {c.expected_top_item} (Failures: {c.failure_count})")
        return 0

    # Execute Evaluation Run
    print("================================================================================")
    print("  Aegis Self-Growing Evaluation Loop")
    print(f"  Dataset: {registry.dataset_path} ({registry.total_count} benchmark cases)")
    print("================================================================================")

    # Initialize DB Session & Embedding Engine
    embedding_provider = OpenAIEmbeddingProvider(mock_mode=True, dimension=64)

    # Use in-memory SQLite for self-contained eval run
    from sqlalchemy.ext.asyncio import create_async_engine

    from aegis_database.base import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with session_factory() as session:
        await seed_mock_eval_corpus(session, embedding_provider)

    retrieval_service = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
    )

    eval_engine = EvalLoopEngine(
        session_factory=session_factory,
        retrieval_service=retrieval_service,
        registry=registry,
    )

    result = await eval_engine.run_evaluation(auto_capture=True)

    print(f"\nEvaluation Run Summary ({result.run_timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}):")
    print(f"  * Total Cases Evaluated:   {result.total_cases}")
    print(f"  * Cases Passed:            {result.passed_cases}/{result.total_cases}")
    print(f"  * Cases Failed:            {result.failed_cases}/{result.total_cases}")
    print(f"  * New Failures Captured:   {result.new_failures_captured} (Suite grew)")
    print(f"  * Recall@5:                {result.recall_at_5 * 100:.1f}% (Gate: >=90%)")
    print(f"  * Precision@5:             {result.precision_at_5 * 100:.1f}% (Gate: >=50%)")
    print(f"  * Evidence Hit Rate:       {result.evidence_hit_rate * 100:.1f}%")
    print(
        f"  * Citation Correctness:    {result.citation_correctness_rate * 100:.1f}% (Gate: >=95%)"
    )
    print(f"  * Unsupported Claim Rate:  {result.unsupported_claim_rate * 100:.1f}%")

    print("\nCase Execution Results:")
    for d in result.details:
        status_icon = "✓ PASS" if d["passed"] else "✗ FAIL"
        print(f"  {status_icon} [{d['source_type']}] '{d['query']}'")
        if not d["passed"]:
            for reason in d["failure_reasons"]:
                print(f"       -> Reason: {reason}")

    print("\n================================================================================")
    if result.suite_passed:
        print("  ✓ EVALUATION SUITE PASSED ALL ACCEPTANCE GATES")
        print("================================================================================")
        return 0
    else:
        print("  ✗ EVALUATION SUITE FAILED ACCEPTANCE CRITERIA")
        print("================================================================================")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
