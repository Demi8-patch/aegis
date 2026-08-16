"""Stage 7: Enhancement Stage - Normalization, deduplication, and structural organization."""

import logging
import uuid
from dataclasses import dataclass
from typing import Any

from aegis_domain.enums import EvidenceSupport
from aegis_pipeline.stages.evidence_binding import (
    BoundKnowledgeItem,
    BoundKnowledgeRelationship,
    EvidenceBindingResult,
)

logger = logging.getLogger(__name__)


@dataclass
class EnhancementResult:
    """Result of the enhancement stage."""

    video_id: uuid.UUID
    enhanced_items: list[BoundKnowledgeItem]
    enhanced_relationships: list[BoundKnowledgeRelationship]
    summary: dict[str, Any]
    classification: dict[str, Any]
    dropped_unsupported_count: int


class EnhancementStage:
    """Stage 7: Enhances knowledge items strictly through normalization, deduplication, and organization.

    CRITICAL BOUNDARY: Strictly prohibits silent modernization, inventing unmentioned facts,
    or altering source conclusions.
    """

    def __init__(
        self,
        allow_unsupported_claims: bool = False,
    ) -> None:
        self.allow_unsupported_claims = allow_unsupported_claims

    @classmethod
    def _normalize_title(cls, title: str) -> str:
        """Normalize casing and whitespace for titles."""
        return " ".join(title.strip().split())

    def execute(
        self,
        binding_result: EvidenceBindingResult,
    ) -> EnhancementResult:
        """Execute enhancement rules on bound items."""
        # 1. Filter out unsupported items if not allowed
        items_to_process = []
        dropped_count = 0
        for item in binding_result.bound_items:
            if not self.allow_unsupported_claims:
                if item.evidence_support == EvidenceSupport.UNSUPPORTED or not item.evidence_ids:
                    dropped_count += 1
                    logger.debug(f"Dropping unsupported claim: {item.title}")
                    continue
            items_to_process.append(item)

        # 2. Deduplicate items by normalized (item_type, normalized_title)
        deduped_map: dict[tuple[str, str], BoundKnowledgeItem] = {}

        for item in items_to_process:
            norm_title = self._normalize_title(item.title)
            key = (item.item_type.value, norm_title.lower())

            if key not in deduped_map:
                deduped_map[key] = BoundKnowledgeItem(
                    item_type=item.item_type,
                    title=norm_title,
                    content=item.content,
                    evidence_ids=list(dict.fromkeys(item.evidence_ids)),
                    evidence_support=item.evidence_support,
                    confidence=item.confidence,
                )
            else:
                # Merge evidence IDs and select highest confidence
                existing = deduped_map[key]
                merged_ev_ids = list(dict.fromkeys(existing.evidence_ids + item.evidence_ids))
                best_confidence = max(existing.confidence, item.confidence)
                best_support = (
                    EvidenceSupport.SUPPORTED
                    if EvidenceSupport.SUPPORTED
                    in (existing.evidence_support, item.evidence_support)
                    else existing.evidence_support
                )
                deduped_map[key] = BoundKnowledgeItem(
                    item_type=existing.item_type,
                    title=existing.title,
                    content=existing.content
                    if len(str(existing.content)) >= len(str(item.content))
                    else item.content,
                    evidence_ids=merged_ev_ids,
                    evidence_support=best_support,
                    confidence=best_confidence,
                )

        enhanced_items = list(deduped_map.values())

        # 3. Clean and validate relationships
        valid_titles = {self._normalize_title(i.title).lower(): i.title for i in enhanced_items}
        enhanced_relationships: list[BoundKnowledgeRelationship] = []
        seen_rel_keys = set()

        for rel in binding_result.bound_relationships:
            norm_src = self._normalize_title(rel.source_title).lower()
            norm_tgt = self._normalize_title(rel.target_title).lower()

            if norm_src in valid_titles and norm_tgt in valid_titles:
                canonical_src = valid_titles[norm_src]
                canonical_tgt = valid_titles[norm_tgt]
                rel_key = (canonical_src, canonical_tgt, rel.relationship_type)
                if rel_key not in seen_rel_keys and canonical_src != canonical_tgt:
                    seen_rel_keys.add(rel_key)
                    enhanced_relationships.append(
                        BoundKnowledgeRelationship(
                            source_title=canonical_src,
                            target_title=canonical_tgt,
                            relationship_type=rel.relationship_type,
                            confidence=rel.confidence,
                            metadata=rel.metadata,
                        )
                    )

        return EnhancementResult(
            video_id=binding_result.video_id,
            enhanced_items=enhanced_items,
            enhanced_relationships=enhanced_relationships,
            summary=binding_result.summary,
            classification=binding_result.classification,
            dropped_unsupported_count=dropped_count,
        )
