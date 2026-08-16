"""Evaluation Benchmark Registry.

Durable, self-growing registry of golden benchmarks and failure-captured regression cases.
"""

import json
import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from aegis_domain.entities import EvalBenchmarkCase
from aegis_domain.enums import EvalCaseSource, EvalFailureMode

logger = logging.getLogger(__name__)

DEFAULT_SEED_BENCHMARKS: list[dict[str, Any]] = [
    {
        "id": "11111111-1111-1111-1111-111111111111",
        "query": "How does Raft leader election work?",
        "failure_mode": "RETRIEVAL_MISS",
        "source_type": "GOLDEN_BENCHMARK",
        "expected_top_item": "Raft Leader Election",
        "expected_evidence_keywords": ["heartbeat timeout", "leader"],
        "min_confidence": 0.80,
        "min_recall_at_5": 1.0,
        "notes": "Core procedural retrieval for consensus election protocol.",
        "resolved": False,
        "failure_count": 0,
    },
    {
        "id": "22222222-2222-2222-2222-222222222222",
        "query": "What is the Raft consensus algorithm?",
        "failure_mode": "RETRIEVAL_MISS",
        "source_type": "GOLDEN_BENCHMARK",
        "expected_top_item": "Raft Consensus Algorithm",
        "expected_evidence_keywords": ["state machine", "replication"],
        "min_confidence": 0.80,
        "min_recall_at_5": 1.0,
        "notes": "Fundamental conceptual definition query.",
        "resolved": False,
        "failure_count": 0,
    },
    {
        "id": "33333333-3333-3333-3333-333333333333",
        "query": "How are log entries replicated across cluster nodes?",
        "failure_mode": "RETRIEVAL_MISS",
        "source_type": "GOLDEN_BENCHMARK",
        "expected_top_item": "Log Replication Protocol",
        "expected_evidence_keywords": ["append entries", "majority"],
        "min_confidence": 0.80,
        "min_recall_at_5": 1.0,
        "notes": "Procedural log replication steps validation.",
        "resolved": False,
        "failure_count": 0,
    },
    {
        "id": "44444444-4444-4444-4444-444444444444",
        "query": "What is the rule for heartbeat timers?",
        "failure_mode": "RETRIEVAL_MISS",
        "source_type": "GOLDEN_BENCHMARK",
        "expected_top_item": "Heartbeat Timer Rule",
        "expected_evidence_keywords": ["heartbeat", "timeout"],
        "min_confidence": 0.75,
        "min_recall_at_5": 1.0,
        "notes": "Rule invariants retrieval checking.",
        "resolved": False,
        "failure_count": 0,
    },
]


class EvalRegistry:
    """Manages persistent golden evaluation benchmarks and dynamically growing regression cases."""

    def __init__(self, dataset_path: str | Path | None = None) -> None:
        if dataset_path is None:
            # Default to infra/eval_dataset/eval_benchmarks.json relative to repo
            self.dataset_path = Path("infra/eval_dataset/eval_benchmarks.json")
        else:
            self.dataset_path = Path(dataset_path)

        self._cases: dict[uuid.UUID, EvalBenchmarkCase] = {}
        self.load()

    def load(self) -> None:
        """Load benchmark cases from JSON file, initializing with seed cases if absent."""
        if self.dataset_path.exists():
            try:
                with open(self.dataset_path, encoding="utf-8") as f:
                    raw_data = json.load(f)

                self._cases.clear()
                for d in raw_data:
                    case = EvalBenchmarkCase(
                        id=uuid.UUID(d["id"]),
                        query=d["query"],
                        failure_mode=EvalFailureMode(d.get("failure_mode", "RETRIEVAL_MISS")),
                        source_type=EvalCaseSource(d.get("source_type", "GOLDEN_BENCHMARK")),
                        expected_top_item=d.get("expected_top_item"),
                        expected_evidence_keywords=d.get("expected_evidence_keywords", []),
                        min_confidence=float(d.get("min_confidence", 0.70)),
                        min_recall_at_5=float(d.get("min_recall_at_5", 1.0)),
                        source_id=d.get("source_id"),
                        video_id=d.get("video_id"),
                        notes=d.get("notes"),
                        resolved=bool(d.get("resolved", False)),
                        failure_count=int(d.get("failure_count", 0)),
                        created_at=datetime.fromisoformat(d["created_at"])
                        if "created_at" in d
                        else datetime.now(UTC),
                        last_evaluated_at=datetime.fromisoformat(d["last_evaluated_at"])
                        if d.get("last_evaluated_at")
                        else None,
                    )
                    self._cases[case.id] = case
                logger.info(
                    f"Loaded {len(self._cases)} eval benchmark cases from {self.dataset_path}"
                )
                return
            except Exception as ex:
                logger.warning(
                    f"Failed to read eval dataset from {self.dataset_path}: {ex}. Using seeds."
                )

        # Initialize from seeds
        self._cases.clear()
        for d in DEFAULT_SEED_BENCHMARKS:
            case = EvalBenchmarkCase(
                id=uuid.UUID(d["id"]),
                query=d["query"],
                failure_mode=EvalFailureMode(d["failure_mode"]),
                source_type=EvalCaseSource(d["source_type"]),
                expected_top_item=d.get("expected_top_item"),
                expected_evidence_keywords=d.get("expected_evidence_keywords", []),
                min_confidence=d.get("min_confidence", 0.70),
                min_recall_at_5=d.get("min_recall_at_5", 1.0),
                notes=d.get("notes"),
                resolved=d.get("resolved", False),
                failure_count=d.get("failure_count", 0),
                created_at=datetime.now(UTC),
            )
            self._cases[case.id] = case

        # Save initialized seed
        self.save()

    def save(self) -> None:
        """Persist current benchmark cases to JSON dataset file."""
        try:
            self.dataset_path.parent.mkdir(parents=True, exist_ok=True)
            serialized = [
                {
                    "id": str(c.id),
                    "query": c.query,
                    "failure_mode": c.failure_mode.value,
                    "source_type": c.source_type.value,
                    "expected_top_item": c.expected_top_item,
                    "expected_evidence_keywords": c.expected_evidence_keywords,
                    "min_confidence": c.min_confidence,
                    "min_recall_at_5": c.min_recall_at_5,
                    "source_id": c.source_id,
                    "video_id": c.video_id,
                    "notes": c.notes,
                    "resolved": c.resolved,
                    "failure_count": c.failure_count,
                    "created_at": c.created_at.isoformat(),
                    "last_evaluated_at": c.last_evaluated_at.isoformat()
                    if c.last_evaluated_at
                    else None,
                }
                for c in self._cases.values()
            ]
            with open(self.dataset_path, "w", encoding="utf-8") as f:
                json.dump(serialized, f, indent=2)
            logger.debug(f"Saved {len(serialized)} eval benchmark cases to {self.dataset_path}")
        except Exception as ex:
            logger.error(f"Failed to persist eval dataset to {self.dataset_path}: {ex}")

    def record_failure(
        self,
        query: str,
        failure_mode: EvalFailureMode | str,
        expected_top_item: str | None = None,
        expected_evidence_keywords: list[str] | None = None,
        source_type: EvalCaseSource = EvalCaseSource.CAPTURED_FAILURE,
        min_confidence: float = 0.70,
        source_id: str | None = None,
        video_id: str | None = None,
        notes: str | None = None,
    ) -> tuple[EvalBenchmarkCase, bool]:
        """Record a failure, dynamically growing the evaluation dataset.

        Returns (case, is_new).
        """
        normalized_q = query.strip().lower()
        if isinstance(failure_mode, str):
            failure_mode = EvalFailureMode(failure_mode)

        # Check for existing matching query
        for case in self._cases.values():
            if case.query.strip().lower() == normalized_q:
                case.failure_count += 1
                case.resolved = False
                case.last_evaluated_at = datetime.now(UTC)
                if expected_top_item:
                    case.expected_top_item = expected_top_item
                if expected_evidence_keywords:
                    case.expected_evidence_keywords = expected_evidence_keywords
                if notes:
                    case.notes = f"{case.notes}; {notes}" if case.notes else notes
                self.save()
                return case, False

        # Create new regression benchmark case
        new_case = EvalBenchmarkCase(
            id=uuid.uuid4(),
            query=query.strip(),
            failure_mode=failure_mode,
            source_type=source_type,
            expected_top_item=expected_top_item,
            expected_evidence_keywords=expected_evidence_keywords or [],
            min_confidence=min_confidence,
            source_id=source_id,
            video_id=video_id,
            notes=notes,
            resolved=False,
            failure_count=1,
            created_at=datetime.now(UTC),
            last_evaluated_at=datetime.now(UTC),
        )
        self._cases[new_case.id] = new_case
        self.save()
        logger.warning(
            f"Eval suite grew on failure! Added new case {new_case.id} for query '{query}' (Mode: {failure_mode.value})"
        )
        return new_case, True

    def mark_resolved(self, case_id: uuid.UUID) -> bool:
        """Mark a benchmark case as resolved."""
        if case_id in self._cases:
            self._cases[case_id].resolved = True
            self.save()
            return True
        return False

    def list_cases(self, filter_unresolved: bool = False) -> list[EvalBenchmarkCase]:
        """Return all benchmark cases in registry."""
        if filter_unresolved:
            return [c for c in self._cases.values() if not c.resolved]
        return list(self._cases.values())

    @property
    def total_count(self) -> int:
        return len(self._cases)

    @property
    def failure_captured_count(self) -> int:
        return sum(
            1 for c in self._cases.values() if c.source_type == EvalCaseSource.CAPTURED_FAILURE
        )
