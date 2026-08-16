"""Evaluation Loop Engine (Self-Growing Active Learning & Quality Verification Loop).

Executes golden and failure-captured benchmark cases against the Aegis compilation and retrieval engines.
Automatically captures new failures, records regression cases, and computes quality metrics.
"""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_domain.entities import EvalBenchmarkCase, EvalSuiteResult
from aegis_domain.enums import EvalCaseSource, EvalFailureMode, ValidationStatus
from aegis_pipeline.eval_registry import EvalRegistry
from aegis_pipeline.stages.validation import ValidationResult
from aegis_retrieval.interfaces import RetrievalService, SearchQuery

logger = logging.getLogger(__name__)


class EvalLoopEngine:
    """Continuous evaluation loop that tests compiler quality and grows its benchmark suite on failures."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        retrieval_service: RetrievalService,
        registry: EvalRegistry | None = None,
    ) -> None:
        self.session_factory = session_factory
        self.retrieval_service = retrieval_service
        self.registry = registry or EvalRegistry()

    async def run_evaluation(
        self,
        cases: list[EvalBenchmarkCase] | None = None,
        auto_capture: bool = True,
        fail_fast: bool = False,
    ) -> EvalSuiteResult:
        """Execute evaluation suite across all benchmark cases and calculate quality metrics."""
        eval_cases = cases if cases is not None else self.registry.list_cases()
        if not eval_cases:
            logger.warning("No evaluation cases found in registry.")
            return EvalSuiteResult(
                id=uuid.uuid4(),
                run_timestamp=datetime.now(UTC),
                total_cases=0,
                passed_cases=0,
                failed_cases=0,
                new_failures_captured=0,
                recall_at_5=0.0,
                precision_at_5=0.0,
                evidence_hit_rate=0.0,
                citation_correctness_rate=0.0,
                unsupported_claim_rate=0.0,
                suite_passed=True,
                details=[],
            )

        passed_count = 0
        failed_count = 0
        new_failures_captured = 0
        recall_hits = 0
        precision_accum = 0.0
        evidence_hits = 0
        total_citations = 0
        valid_citations = 0
        unsupported_claims_count = 0
        details: list[dict[str, Any]] = []

        for case in eval_cases:
            case_passed = True
            failure_reasons: list[str] = []

            try:
                search_query = SearchQuery(
                    text=case.query,
                    limit=5,
                    min_confidence=0.0,
                )
                search_res = await self.retrieval_service.search(search_query)

                if search_res.total_found == 0 or not search_res.results:
                    case_passed = False
                    failure_reasons.append("No results returned for query.")
                    if auto_capture:
                        _, is_new = self.registry.record_failure(
                            query=case.query,
                            failure_mode=EvalFailureMode.RETRIEVAL_MISS,
                            expected_top_item=case.expected_top_item,
                            notes="Zero results returned during evaluation.",
                        )
                        if is_new:
                            new_failures_captured += 1
                else:
                    retrieved_titles = [r.title for r in search_res.results]
                    top_item = search_res.results[0]

                    # 1. Check Recall@5
                    if case.expected_top_item:
                        if case.expected_top_item in retrieved_titles:
                            recall_hits += 1
                        else:
                            case_passed = False
                            failure_reasons.append(
                                f"Expected top item '{case.expected_top_item}' missing from top 5."
                            )

                    # 2. Check Precision@5 (titles containing query keywords)
                    keywords = [w.lower() for w in case.query.split() if len(w) > 3]
                    matched_items = sum(
                        1
                        for t in retrieved_titles
                        if any(kw in t.lower() for kw in keywords)
                        or (case.expected_top_item and case.expected_top_item in t)
                    )
                    precision_accum += matched_items / max(1, len(retrieved_titles))

                    # 3. Check Confidence Threshold
                    if top_item.confidence < case.min_confidence:
                        case_passed = False
                        failure_reasons.append(
                            f"Top item confidence {top_item.confidence:.2f} below threshold {case.min_confidence:.2f}."
                        )

                    # 4. Check Evidence Hit Rate & Citation Correctness
                    if top_item.evidence:
                        evidence_hits += 1
                        for ev in top_item.evidence:
                            total_citations += 1
                            if (
                                ev.start_seconds is not None
                                and ev.end_seconds is not None
                                and ev.start_seconds <= ev.end_seconds
                                and ev.snippet
                                and len(ev.snippet.strip()) > 0
                            ):
                                valid_citations += 1
                            else:
                                case_passed = False
                                failure_reasons.append(
                                    f"Invalid citation timestamps [{ev.start_seconds}, {ev.end_seconds}] or empty snippet."
                                )

                        # Check expected evidence keywords if defined
                        if case.expected_evidence_keywords:
                            combined_snippets = " ".join(
                                (ev.snippet or "").lower() for ev in top_item.evidence
                            )
                            missing_kw = [
                                kw
                                for kw in case.expected_evidence_keywords
                                if kw.lower() not in combined_snippets
                            ]
                            if missing_kw:
                                case_passed = False
                                failure_reasons.append(
                                    f"Evidence missing required keywords: {missing_kw}"
                                )
                    else:
                        unsupported_claims_count += 1
                        if case.expected_evidence_keywords:
                            case_passed = False
                            failure_reasons.append("Missing evidence attachment.")

            except Exception as ex:
                case_passed = False
                failure_reasons.append(f"Execution exception: {ex}")

            if case_passed:
                passed_count += 1
                case.resolved = True
                case.last_evaluated_at = datetime.now(UTC)
            else:
                failed_count += 1
                case.resolved = False
                case.last_evaluated_at = datetime.now(UTC)
                if auto_capture and case.source_type == EvalCaseSource.GOLDEN_BENCHMARK:
                    _, is_new = self.registry.record_failure(
                        query=case.query,
                        failure_mode=case.failure_mode,
                        expected_top_item=case.expected_top_item,
                        expected_evidence_keywords=case.expected_evidence_keywords,
                        notes="; ".join(failure_reasons),
                    )
                    if is_new:
                        new_failures_captured += 1

                if fail_fast:
                    break

            details.append(
                {
                    "case_id": str(case.id),
                    "query": case.query,
                    "passed": case_passed,
                    "failure_reasons": failure_reasons,
                    "expected_top_item": case.expected_top_item,
                    "source_type": case.source_type.value,
                }
            )

        total_cases = len(eval_cases)
        recall_at_5 = recall_hits / max(1, total_cases)
        precision_at_5 = precision_accum / max(1, total_cases)
        evidence_hit_rate = evidence_hits / max(1, total_cases)
        citation_correctness_rate = (
            (valid_citations / total_citations) if total_citations > 0 else 1.0
        )
        unsupported_claim_rate = unsupported_claims_count / max(1, total_cases)

        # Suite acceptance gate criteria
        suite_passed = (
            passed_count == total_cases
            and recall_at_5 >= 0.90
            and precision_at_5 >= 0.35
            and citation_correctness_rate >= 0.95
        )

        # Persist updated registry statuses
        self.registry.save()

        return EvalSuiteResult(
            id=uuid.uuid4(),
            run_timestamp=datetime.now(UTC),
            total_cases=total_cases,
            passed_cases=passed_count,
            failed_cases=failed_count,
            new_failures_captured=new_failures_captured,
            recall_at_5=round(recall_at_5, 4),
            precision_at_5=round(precision_at_5, 4),
            evidence_hit_rate=round(evidence_hit_rate, 4),
            citation_correctness_rate=round(citation_correctness_rate, 4),
            unsupported_claim_rate=round(unsupported_claim_rate, 4),
            suite_passed=suite_passed,
            details=details,
        )

    def capture_validation_failure(
        self,
        validation_result: ValidationResult,
    ) -> list[EvalBenchmarkCase]:
        """Capture failures from a failed or needs-review pipeline validation stage into the eval suite."""
        captured: list[EvalBenchmarkCase] = []
        if validation_result.validation_status in (
            ValidationStatus.INVALID,
            ValidationStatus.NEEDS_REVIEW,
        ):
            for err in validation_result.validation_errors:
                case, _ = self.registry.record_failure(
                    query=f"Validation Check: {err[:80]}",
                    failure_mode=EvalFailureMode.VALIDATION_REJECTION,
                    source_type=EvalCaseSource.CAPTURED_FAILURE,
                    video_id=str(validation_result.video_id),
                    notes=f"Auto-captured from pipeline stage 8 validation error: {err}",
                )
                captured.append(case)

        return captured

    def capture_review_rejection(
        self,
        entity_title: str,
        rejection_reason: str,
        video_id: str | None = None,
    ) -> EvalBenchmarkCase:
        """Capture human reviewer rejection into the evaluation suite."""
        case, _ = self.registry.record_failure(
            query=f"Review Rejection: {entity_title}",
            failure_mode=EvalFailureMode.UNSUPPORTED_CLAIM,
            source_type=EvalCaseSource.REVIEW_REJECTION,
            video_id=video_id,
            notes=f"Human reviewer rejected claim: {rejection_reason}",
        )
        return case
