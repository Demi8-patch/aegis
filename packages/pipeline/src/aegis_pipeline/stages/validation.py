"""Stage 8: Validation Stage - Structural, referential, evidence coverage, and contradiction checking."""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.review import ReviewTaskModel
from aegis_database.repositories.review_repo import ReviewTaskRepository
from aegis_domain.enums import (
    EvidenceSupport,
    ReviewTaskStatus,
    ValidationStatus,
)
from aegis_pipeline.stages.enhancement import EnhancementResult
from aegis_pipeline.stages.evidence_binding import (
    BoundKnowledgeItem,
    BoundKnowledgeRelationship,
)

logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of the validation stage."""

    video_id: uuid.UUID
    validation_status: ValidationStatus
    confidence: float
    validation_errors: list[str]
    validated_items: list[BoundKnowledgeItem]
    validated_relationships: list[BoundKnowledgeRelationship]
    summary: dict[str, Any]
    classification: dict[str, Any]
    review_task_id: uuid.UUID | None


class ValidationStage:
    """Stage 8: Evaluates extracted knowledge for validity, evidence coverage, and consistency."""

    def __init__(
        self,
        session: AsyncSession,
        min_supported_ratio: float = 0.60,
    ) -> None:
        self.session = session
        self.min_supported_ratio = min_supported_ratio
        self.review_repo = ReviewTaskRepository(session)

    async def execute(
        self,
        enhancement_result: EnhancementResult,
    ) -> ValidationResult:
        """Validate enhanced knowledge items and create review tasks if necessary."""
        video_id = enhancement_result.video_id
        items = enhancement_result.enhanced_items
        relationships = enhancement_result.enhanced_relationships
        errors: list[str] = []

        # 1. Structural check
        if not items:
            errors.append("No knowledge items extracted from video source.")

        for item in items:
            if not item.title or not item.title.strip():
                errors.append(f"Knowledge item has empty title: {item}")
            if not isinstance(item.content, dict):
                errors.append(f"Knowledge item '{item.title}' has invalid content structure.")

        # 2. Referential check
        item_titles = {i.title.lower() for i in items}
        for rel in relationships:
            if rel.source_title.lower() not in item_titles:
                errors.append(f"Relationship source '{rel.source_title}' does not exist.")
            if rel.target_title.lower() not in item_titles:
                errors.append(f"Relationship target '{rel.target_title}' does not exist.")

        # 3. Evidence grounding and coverage calculation
        total_items = len(items)
        if total_items > 0:
            supported_count = sum(
                1 for i in items if i.evidence_support == EvidenceSupport.SUPPORTED
            )
            partially_supported_count = sum(
                1 for i in items if i.evidence_support == EvidenceSupport.PARTIALLY_SUPPORTED
            )
            contradicted_count = sum(
                1 for i in items if i.evidence_support == EvidenceSupport.CONTRADICTED
            )
            unsupported_count = sum(
                1 for i in items if i.evidence_support == EvidenceSupport.UNSUPPORTED
            )

            coverage_score = (supported_count + 0.5 * partially_supported_count) / total_items
            avg_confidence = sum(i.confidence for i in items) / total_items

            if contradicted_count > 0:
                errors.append(f"Detected {contradicted_count} contradicted claims.")
            if unsupported_count > total_items * 0.3:
                errors.append(f"High unsupported claim rate: {unsupported_count}/{total_items}.")
        else:
            coverage_score = 0.0
            avg_confidence = 0.0

        # Determine validation status
        if not items or coverage_score < 0.3 or any("contradicted" in e.lower() for e in errors):
            validation_status = ValidationStatus.INVALID
            overall_confidence = round(min(0.4, avg_confidence), 4)
        elif coverage_score < self.min_supported_ratio or errors:
            validation_status = ValidationStatus.NEEDS_REVIEW
            overall_confidence = round(min(0.75, avg_confidence), 4)
        else:
            validation_status = ValidationStatus.VALID
            overall_confidence = round(max(0.85, avg_confidence), 4)

        # Create ReviewTask in DB if not fully valid
        review_task_id = None
        if validation_status in (ValidationStatus.NEEDS_REVIEW, ValidationStatus.INVALID):
            review_task = ReviewTaskModel(
                id=uuid.uuid4(),
                entity_type="Video",
                entity_id=video_id,
                reason=f"Validation resulted in {validation_status.value}: {'; '.join(errors[:3])}",
                status=ReviewTaskStatus.PENDING,
                details={
                    "validation_errors": errors,
                    "coverage_score": coverage_score,
                    "total_items": total_items,
                },
                created_at=datetime.now(UTC),
            )
            await self.review_repo.create(review_task)
            await self.session.commit()
            review_task_id = review_task.id

        return ValidationResult(
            video_id=video_id,
            validation_status=validation_status,
            confidence=overall_confidence,
            validation_errors=errors,
            validated_items=items,
            validated_relationships=relationships,
            summary=enhancement_result.summary,
            classification=enhancement_result.classification,
            review_task_id=review_task_id,
        )
