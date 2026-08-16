"""Aegis Pipeline Package."""

from aegis_pipeline.eval_loop import EvalLoopEngine
from aegis_pipeline.eval_registry import DEFAULT_SEED_BENCHMARKS, EvalRegistry
from aegis_pipeline.idempotency import (
    IdempotencyEngine,
    IdempotentExecutionResult,
    generate_operation_key,
)
from aegis_pipeline.lease import LeaseManager
from aegis_pipeline.reconciler import (
    ReconcilerService,
    ReconciliationReport,
)
from aegis_pipeline.stages import (
    AcquireResult,
    AcquireStage,
    AegisPipeline,
    BoundKnowledgeItem,
    BoundKnowledgeRelationship,
    DiscoverResult,
    DiscoverStage,
    EnhancementResult,
    EnhancementStage,
    EvidenceBindingResult,
    EvidenceBindingStage,
    EvidenceResult,
    EvidenceStage,
    ExtractionResult,
    ExtractionStage,
    PackagingResult,
    PackagingStage,
    PipelineExecutionResult,
    SegmentationResult,
    SegmentationStage,
    SegmentInfo,
    ValidationResult,
    ValidationStage,
)

# Backward-compatible alias
Reconciler = ReconcilerService

__all__ = [
    # Idempotency & Lease
    "IdempotencyEngine",
    "IdempotentExecutionResult",
    "generate_operation_key",
    "LeaseManager",
    "ReconcilerService",
    "Reconciler",
    "ReconciliationReport",
    # Evaluation Loop
    "EvalLoopEngine",
    "EvalRegistry",
    "DEFAULT_SEED_BENCHMARKS",
    # Stages
    "DiscoverStage",
    "DiscoverResult",
    "AcquireStage",
    "AcquireResult",
    "EvidenceStage",
    "EvidenceResult",
    "SegmentationStage",
    "SegmentInfo",
    "SegmentationResult",
    "ExtractionStage",
    "ExtractionResult",
    "EvidenceBindingStage",
    "BoundKnowledgeItem",
    "BoundKnowledgeRelationship",
    "EvidenceBindingResult",
    "EnhancementStage",
    "EnhancementResult",
    "ValidationStage",
    "ValidationResult",
    "PackagingStage",
    "PackagingResult",
    "AegisPipeline",
    "PipelineExecutionResult",
]
