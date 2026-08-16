"""Aegis Self-Growing Evaluation Loop Command."""

import argparse
import asyncio
import os
import sys

from aegis_database.session import create_engine_and_session
from aegis_domain.enums import EvalFailureMode
from aegis_pipeline.eval_loop import EvalLoopEngine
from aegis_pipeline.eval_registry import EvalRegistry
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_retrieval.engine import HybridRetrievalEngine


async def run_eval(
    benchmark_file: str | None = None,
    list_cases: bool = False,
    record_failure: str | None = None,
    failure_mode: str = "RETRIEVAL_MISS",
    failure_notes: str | None = None,
    target_evidence_id: str | None = None,
) -> int:
    """Execute continuous retrieval & grounding evaluation, list cases, or record regressions."""
    registry = EvalRegistry(registry_path=benchmark_file)

    if list_cases:
        cases = registry.list_cases()
        print("=" * 80)
        print(f" Registered Evaluation Benchmarks & Regressions ({len(cases)} Cases)")
        print("=" * 80)
        for c in cases:
            reg_tag = (
                "\033[33m[REGRESSION]\033[0m" if c.is_regression else "\033[36m[BENCHMARK]\033[0m"
            )
            print(f" {reg_tag} {c.id[:8]} | {c.query}")
            print(
                f"     Mode: {c.failure_mode.value if c.failure_mode else 'BASELINE'}, Min Recall: {c.min_recall}"
            )
        print("=" * 80)
        return 0

    if record_failure:
        mode_enum = EvalFailureMode(failure_mode.upper())
        case = registry.record_regression(
            query=record_failure,
            failure_mode=mode_enum,
            expected_evidence_ids=[target_evidence_id] if target_evidence_id else [],
            notes=failure_notes or "Manually recorded regression failure",
        )
        print(f" [✓] Successfully registered regression case: '{case.query}' (ID: {case.id})")
        return 0

    # Execute full evaluation loop
    print("=" * 80)
    print(" Aegis Self-Growing Evaluation Loop — Continuous Benchmark")
    print("=" * 80)

    db_url = os.getenv("DATABASE_URL")
    engine, session_factory = create_engine_and_session(db_url)
    embedding_provider = OpenAIEmbeddingProvider()
    retrieval_service = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
    )

    eval_engine = EvalLoopEngine(
        retrieval_service=retrieval_service,
        eval_registry=registry,
    )

    report = await eval_engine.run_evaluation(min_confidence=0.7)

    print(f" Total Cases Evaluated : {report.total_cases}")
    print(f" Passed Cases          : {report.passed_cases}")
    print(f" Failed Cases          : {report.failed_cases}")
    print(f" Mean Recall@5         : {report.mean_recall:.2%}")
    print(f" Citation Correctness  : {report.citation_correctness:.2%}")
    print("-" * 80)

    if report.failed_cases == 0 and report.mean_recall >= 0.90:
        print(" \033[32m[PASS]\033[0m All evaluation benchmarks and regression gates passed!")
        print("=" * 80)
        return 0
    else:
        print(" \033[31m[FAIL]\033[0m Evaluation metrics fell below required acceptance gates.")
        print("=" * 80)
        return 1


def main(args: argparse.Namespace) -> None:
    """CLI entrypoint for eval command."""
    code = asyncio.run(
        run_eval(
            benchmark_file=getattr(args, "benchmark_file", None),
            list_cases=getattr(args, "list_cases", False),
            record_failure=getattr(args, "record_failure", None),
            failure_mode=getattr(args, "failure_mode", "RETRIEVAL_MISS"),
            failure_notes=getattr(args, "notes", None),
            target_evidence_id=getattr(args, "evidence_id", None),
        )
    )
    sys.exit(code)
