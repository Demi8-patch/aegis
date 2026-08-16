"""Unit tests for EnhancementStage."""

import uuid

from aegis_domain.enums import EvidenceSupport, KnowledgeItemType
from aegis_pipeline.stages.enhancement import EnhancementStage
from aegis_pipeline.stages.evidence_binding import (
    BoundKnowledgeItem,
    BoundKnowledgeRelationship,
    EvidenceBindingResult,
)


def test_enhancement_deduplication_and_unsupported_filtering():
    """Verify deduplication, evidence ID merging, and unsupported claim dropping."""
    stage = EnhancementStage(allow_unsupported_claims=False)

    ev_1 = str(uuid.uuid4())
    ev_2 = str(uuid.uuid4())

    bound_items = [
        # Duplicate concept 1
        BoundKnowledgeItem(
            item_type=KnowledgeItemType.CONCEPT,
            title="Durable State Machine",
            content={"def": "State machine with DB backing."},
            evidence_ids=[ev_1],
            evidence_support=EvidenceSupport.SUPPORTED,
            confidence=0.90,
        ),
        # Duplicate concept 2 (different casing and additional evidence)
        BoundKnowledgeItem(
            item_type=KnowledgeItemType.CONCEPT,
            title="  durable state machine  ",
            content={"def": "Longer detailed state machine definition."},
            evidence_ids=[ev_2],
            evidence_support=EvidenceSupport.SUPPORTED,
            confidence=0.95,
        ),
        # Unsupported claim
        BoundKnowledgeItem(
            item_type=KnowledgeItemType.FACT,
            title="Invented Future Modernization",
            content={"info": "Not in source evidence."},
            evidence_ids=[],
            evidence_support=EvidenceSupport.UNSUPPORTED,
            confidence=0.2,
        ),
    ]

    bound_rels = [
        BoundKnowledgeRelationship(
            source_title="Durable State Machine",
            target_title="Durable State Machine",  # Self loop
            relationship_type="RELATES_TO",
            confidence=0.8,
            metadata={},
        )
    ]

    binding_res = EvidenceBindingResult(
        video_id=uuid.uuid4(),
        bound_items=bound_items,
        bound_relationships=bound_rels,
        summary={"brief": "Summary"},
        classification={"domain": "Software"},
        support_stats={},
    )

    result = stage.execute(binding_res)

    # Unsupported claim was dropped
    assert result.dropped_unsupported_count == 1
    assert len(result.enhanced_items) == 1

    # Concepts were merged
    merged = result.enhanced_items[0]
    assert merged.title == "Durable State Machine"
    assert set(merged.evidence_ids) == {ev_1, ev_2}
    assert merged.confidence == 0.95

    # Self-loop relationship was filtered out
    assert len(result.enhanced_relationships) == 0
