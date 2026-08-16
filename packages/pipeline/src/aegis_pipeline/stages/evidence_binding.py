"""Stage 6: Evidence Binding Stage - Binds extracted claims to evidence timeline items."""

import json
import logging
import re
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_domain.enums import EvidenceSupport, KnowledgeItemType
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class BoundKnowledgeItem:
    """Structured knowledge item bound to evidence timeline records."""

    item_type: KnowledgeItemType
    title: str
    content: dict[str, Any]
    evidence_ids: list[str]
    evidence_support: EvidenceSupport
    confidence: float


@dataclass
class BoundKnowledgeRelationship:
    """Semantic relationship linking knowledge items."""

    source_title: str
    target_title: str
    relationship_type: str
    confidence: float
    metadata: dict[str, Any]


@dataclass
class EvidenceBindingResult:
    """Result of the evidence binding stage."""

    video_id: uuid.UUID
    bound_items: list[BoundKnowledgeItem]
    bound_relationships: list[BoundKnowledgeRelationship]
    summary: dict[str, Any]
    classification: dict[str, Any]
    support_stats: dict[str, int]


class EvidenceBindingStage:
    """Stage 6: Binds extracted knowledge items to evidence timeline items and assesses support."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
        schema_version: str = "1.0.0",
    ) -> None:
        self.session = session
        self.storage = storage
        self.schema_version = schema_version
        self.artifact_repo = ArtifactRepository(session)

    @classmethod
    def _extract_keywords(cls, text: str) -> set[str]:
        """Extract alphanumeric words for token matching."""
        words = re.findall(r"\b[a-zA-Z0-9_-]{3,}\b", text.lower())
        stopwords = {
            "the",
            "and",
            "that",
            "have",
            "for",
            "not",
            "with",
            "you",
            "this",
            "but",
            "his",
            "from",
            "they",
            "say",
            "her",
            "she",
            "will",
            "one",
            "all",
            "would",
            "there",
            "their",
            "what",
            "out",
            "about",
            "who",
            "get",
            "which",
            "go",
            "me",
        }
        return {w for w in words if w not in stopwords}

    def _bind_single_item(
        self,
        item_type: KnowledgeItemType,
        title: str,
        content_dict: dict[str, Any],
        segment_ev_ids: list[str],
        timeline_map: dict[str, dict[str, Any]],
    ) -> BoundKnowledgeItem:
        """Bind a single item to evidence IDs and evaluate support."""
        search_text = f"{title} {json.dumps(content_dict)}"
        item_keywords = self._extract_keywords(search_text)

        matched_evidence_ids: list[str] = []
        max_overlap_ratio = 0.0

        # First check segment evidence IDs
        candidate_ids = segment_ev_ids if segment_ev_ids else list(timeline_map.keys())

        for ev_id in candidate_ids:
            ev_data = timeline_map.get(ev_id)
            if not ev_data:
                continue
            ev_text = ev_data.get("content", "")
            ev_keywords = self._extract_keywords(ev_text)
            if not ev_keywords or not item_keywords:
                continue

            intersection = item_keywords.intersection(ev_keywords)
            overlap_ratio = len(intersection) / min(len(item_keywords), len(ev_keywords))

            if overlap_ratio > 0.15 or len(intersection) >= 2:
                matched_evidence_ids.append(ev_id)
                if overlap_ratio > max_overlap_ratio:
                    max_overlap_ratio = overlap_ratio

        # Fallback to segment evidence IDs if no specific token overlap but segment context exists
        if not matched_evidence_ids and segment_ev_ids:
            matched_evidence_ids = segment_ev_ids[:3]
            max_overlap_ratio = 0.2

        # Assess support level
        if max_overlap_ratio >= 0.35 or len(matched_evidence_ids) >= 2:
            support = EvidenceSupport.SUPPORTED
            confidence = min(0.98, max(0.85, 0.70 + max_overlap_ratio * 0.3))
        elif max_overlap_ratio > 0.10 or len(matched_evidence_ids) == 1:
            support = EvidenceSupport.PARTIALLY_SUPPORTED
            confidence = min(0.84, max(0.60, 0.50 + max_overlap_ratio * 0.3))
        else:
            support = EvidenceSupport.UNSUPPORTED
            confidence = 0.30

        return BoundKnowledgeItem(
            item_type=item_type,
            title=title,
            content=content_dict,
            evidence_ids=matched_evidence_ids,
            evidence_support=support,
            confidence=round(confidence, 4),
        )

    async def execute(
        self,
        video_id: uuid.UUID,
        normalized_extraction_artifact_id: uuid.UUID,
        evidence_timeline_artifact_id: uuid.UUID,
    ) -> EvidenceBindingResult:
        """Execute evidence binding for all extracted items."""
        # 1. Fetch artifacts
        norm_art = await self.artifact_repo.get_by_id(normalized_extraction_artifact_id)
        if not norm_art:
            raise ValueError(
                f"Normalized extraction artifact {normalized_extraction_artifact_id} not found"
            )
        timeline_art = await self.artifact_repo.get_by_id(evidence_timeline_artifact_id)
        if not timeline_art:
            raise ValueError(
                f"Evidence timeline artifact {evidence_timeline_artifact_id} not found"
            )

        raw_norm = await self.storage.retrieve(norm_art.storage_uri)
        extracted_data: dict[str, Any] = json.loads(raw_norm.decode("utf-8"))

        raw_timeline = await self.storage.retrieve(timeline_art.storage_uri)
        timeline_entries: list[dict[str, Any]] = json.loads(raw_timeline.decode("utf-8"))
        timeline_map = {str(e.get("id")): e for e in timeline_entries}

        bound_items: list[BoundKnowledgeItem] = []

        # Concepts
        for c in extracted_data.get("concepts", []):
            seg_ids = c.get("_segment", {}).get("evidence_ids", [])
            content = {k: v for k, v in c.items() if not k.startswith("_")}
            bound_items.append(
                self._bind_single_item(
                    item_type=KnowledgeItemType.CONCEPT,
                    title=c.get("title", "Untitled Concept"),
                    content_dict=content,
                    segment_ev_ids=seg_ids,
                    timeline_map=timeline_map,
                )
            )

        # Facts
        for f in extracted_data.get("facts", []):
            seg_ids = f.get("_segment", {}).get("evidence_ids", [])
            content = {k: v for k, v in f.items() if not k.startswith("_")}
            bound_items.append(
                self._bind_single_item(
                    item_type=KnowledgeItemType.FACT,
                    title=f.get("statement", "Factual Claim")[:100],
                    content_dict=content,
                    segment_ev_ids=seg_ids,
                    timeline_map=timeline_map,
                )
            )

        # Procedures
        for p in extracted_data.get("procedures", []):
            seg_ids = p.get("_segment", {}).get("evidence_ids", [])
            content = {k: v for k, v in p.items() if not k.startswith("_")}
            bound_items.append(
                self._bind_single_item(
                    item_type=KnowledgeItemType.PROCEDURE,
                    title=p.get("title", "Procedure Workflow"),
                    content_dict=content,
                    segment_ev_ids=seg_ids,
                    timeline_map=timeline_map,
                )
            )

        # Rules
        for r in extracted_data.get("rules", []):
            seg_ids = r.get("_segment", {}).get("evidence_ids", [])
            content = {k: v for k, v in r.items() if not k.startswith("_")}
            bound_items.append(
                self._bind_single_item(
                    item_type=KnowledgeItemType.RULE,
                    title=r.get("name", "Operational Rule"),
                    content_dict=content,
                    segment_ev_ids=seg_ids,
                    timeline_map=timeline_map,
                )
            )

        # Examples
        for ex in extracted_data.get("examples", []):
            seg_ids = ex.get("_segment", {}).get("evidence_ids", [])
            content = {k: v for k, v in ex.items() if not k.startswith("_")}
            bound_items.append(
                self._bind_single_item(
                    item_type=KnowledgeItemType.EXAMPLE,
                    title=ex.get("title", "Example Illustration"),
                    content_dict=content,
                    segment_ev_ids=seg_ids,
                    timeline_map=timeline_map,
                )
            )

        # Prerequisites
        for pr in extracted_data.get("prerequisites", []):
            seg_ids = pr.get("_segment", {}).get("evidence_ids", [])
            content = {k: v for k, v in pr.items() if not k.startswith("_")}
            bound_items.append(
                self._bind_single_item(
                    item_type=KnowledgeItemType.PREREQUISITE,
                    title=pr.get("title", "Prerequisite"),
                    content_dict=content,
                    segment_ev_ids=seg_ids,
                    timeline_map=timeline_map,
                )
            )

        # Outcomes
        for out in extracted_data.get("outcomes", []):
            seg_ids = out.get("_segment", {}).get("evidence_ids", [])
            content = {k: v for k, v in out.items() if not k.startswith("_")}
            bound_items.append(
                self._bind_single_item(
                    item_type=KnowledgeItemType.OUTCOME,
                    title=out.get("title", "Expected Outcome"),
                    content_dict=content,
                    segment_ev_ids=seg_ids,
                    timeline_map=timeline_map,
                )
            )

        # Relationships
        bound_relationships: list[BoundKnowledgeRelationship] = []
        for rel in extracted_data.get("relationships", []):
            bound_relationships.append(
                BoundKnowledgeRelationship(
                    source_title=rel.get("source_title", ""),
                    target_title=rel.get("target_title", ""),
                    relationship_type=rel.get("relationship_type", "RELATES_TO"),
                    confidence=float(rel.get("confidence", 0.85)),
                    metadata=rel.get("metadata", {}),
                )
            )

        # Calculate statistics
        support_stats = {
            EvidenceSupport.SUPPORTED.value: sum(
                1 for i in bound_items if i.evidence_support == EvidenceSupport.SUPPORTED
            ),
            EvidenceSupport.PARTIALLY_SUPPORTED.value: sum(
                1 for i in bound_items if i.evidence_support == EvidenceSupport.PARTIALLY_SUPPORTED
            ),
            EvidenceSupport.CONTRADICTED.value: sum(
                1 for i in bound_items if i.evidence_support == EvidenceSupport.CONTRADICTED
            ),
            EvidenceSupport.UNSUPPORTED.value: sum(
                1 for i in bound_items if i.evidence_support == EvidenceSupport.UNSUPPORTED
            ),
        }

        return EvidenceBindingResult(
            video_id=video_id,
            bound_items=bound_items,
            bound_relationships=bound_relationships,
            summary=extracted_data.get("summary", {}),
            classification=extracted_data.get("classification", {}),
            support_stats=support_stats,
        )
