"""Hybrid semantic and lexical retrieval engine with score fusion and evidence provenance."""

import json
import logging
import math
import re
import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import KnowledgeItemModel, KnowledgePackageModel
from aegis_domain.enums import EvidenceSupport, KnowledgePackageStatus, ValidationStatus
from aegis_providers.interfaces import EmbeddingProvider
from aegis_retrieval.interfaces import (
    EvidenceCitation,
    RetrievalService,
    SearchQuery,
    SearchResultItem,
    SearchResults,
)

logger = logging.getLogger(__name__)


class HybridRetrievalEngine(RetrievalService):
    """Hybrid semantic + lexical knowledge retrieval engine with evidence-aware ranking."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        embedding_provider: EmbeddingProvider,
        semantic_weight: float = 0.45,
        lexical_weight: float = 0.25,
        confidence_weight: float = 0.15,
        evidence_weight: float = 0.10,
        version_weight: float = 0.05,
    ) -> None:
        self.session_factory = session_factory
        self.embedding_provider = embedding_provider
        self.semantic_weight = semantic_weight
        self.lexical_weight = lexical_weight
        self.confidence_weight = confidence_weight
        self.evidence_weight = evidence_weight
        self.version_weight = version_weight

    @staticmethod
    def _cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
        """Compute cosine similarity between two vectors."""
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=True))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        cos_sim = dot / (norm_a * norm_b)
        # Normalize from [-1.0, 1.0] to [0.0, 1.0]
        return max(0.0, min(1.0, (cos_sim + 1.0) / 2.0))

    @staticmethod
    def _compute_lexical_score(query_text: str, title: str, search_text: str) -> float:
        """Compute lexical matching score based on query token matches in title and search_text."""
        # Tokenize query
        q_tokens = [t.lower() for t in re.findall(r"\w+", query_text) if len(t) > 1]
        if not q_tokens:
            return 0.0

        title_lower = title.lower()
        search_lower = search_text.lower()

        title_hits = sum(1 for tok in q_tokens if tok in title_lower)
        search_hits = sum(1 for tok in q_tokens if tok in search_lower)

        # Title hits are weighted 2x
        total_possible = len(q_tokens) * 2.0
        weighted_score = (title_hits * 2.0) + search_hits
        return min(1.0, weighted_score / total_possible)

    async def search(self, query: SearchQuery) -> SearchResults:
        """Execute hybrid search combining vector similarity and lexical ranking."""
        # 1. Generate query embedding
        query_vectors = await self.embedding_provider.embed_texts([query.text])
        query_vec = query_vectors[0] if query_vectors else []

        async with self.session_factory() as session:
            # 2. Query candidate knowledge items from PUBLISHED packages
            stmt = (
                select(KnowledgeItemModel, KnowledgePackageModel, EmbeddingModel)
                .join(
                    KnowledgePackageModel, KnowledgeItemModel.package_id == KnowledgePackageModel.id
                )
                .outerjoin(
                    EmbeddingModel, EmbeddingModel.knowledge_item_id == KnowledgeItemModel.id
                )
                .where(
                    KnowledgePackageModel.status == KnowledgePackageStatus.PUBLISHED,
                    KnowledgePackageModel.validation_status == ValidationStatus.VALID,
                )
            )

            if query.min_confidence > 0.0:
                stmt = stmt.where(KnowledgeItemModel.confidence >= query.min_confidence)

            if query.item_types:
                types = [t.upper() if isinstance(t, str) else t.value for t in query.item_types]
                stmt = stmt.where(KnowledgeItemModel.item_type.in_(types))

            if query.package_ids:
                stmt = stmt.where(KnowledgeItemModel.package_id.in_(query.package_ids))

            res = await session.execute(stmt)
            rows = res.all()

            if not rows:
                return SearchResults(query=query.text, total_found=0, results=[])

            # 3. Score each candidate
            scored_candidates: list[tuple[float, KnowledgeItemModel, KnowledgePackageModel]] = []
            for item, package, emb_model in rows:
                # Semantic score
                sem_score = 0.0
                if emb_model and emb_model.embedding:
                    emb_val = emb_model.embedding
                    if isinstance(emb_val, str):
                        try:
                            emb_val = json.loads(emb_val)
                        except Exception:
                            emb_val = []
                    sem_score = self._cosine_similarity(query_vec, emb_val)

                # Lexical score
                search_text = emb_model.search_text if (emb_model and emb_model.search_text) else ""
                if isinstance(search_text, list):
                    search_text = " ".join(str(x) for x in search_text)
                elif isinstance(search_text, dict):
                    search_text = json.dumps(search_text)
                else:
                    search_text = str(search_text or "")
                lex_score = self._compute_lexical_score(query.text, item.title, search_text)

                # Confidence score
                conf_score = float(item.confidence) if item.confidence is not None else 0.5

                # Evidence score
                has_evidence = bool(item.evidence_ids and len(item.evidence_ids) > 0)
                if item.evidence_support == EvidenceSupport.SUPPORTED and has_evidence:
                    evid_score = 1.0
                elif item.evidence_support == EvidenceSupport.PARTIALLY_SUPPORTED and has_evidence:
                    evid_score = 0.7
                elif has_evidence:
                    evid_score = 0.4
                else:
                    evid_score = 0.0

                # Version score
                ver_score = min(1.0, float(package.package_version) / 3.0)

                # Score fusion
                total_score = (
                    (self.semantic_weight * sem_score)
                    + (self.lexical_weight * lex_score)
                    + (self.confidence_weight * conf_score)
                    + (self.evidence_weight * evid_score)
                    + (self.version_weight * ver_score)
                )

                scored_candidates.append((total_score, item, package))

            # 4. Rank candidates by score descending
            scored_candidates.sort(key=lambda x: x[0], reverse=True)
            top_candidates = scored_candidates[: query.limit]

            # 5. Gather evidence IDs across top candidates and batch fetch evidence
            all_evidence_ids: set[uuid.UUID] = set()
            for _, item, _ in top_candidates:
                if item.evidence_ids:
                    for ev_id in item.evidence_ids:
                        try:
                            all_evidence_ids.add(
                                uuid.UUID(ev_id) if isinstance(ev_id, str) else ev_id
                            )
                        except (ValueError, TypeError):
                            pass

            evidence_map: dict[uuid.UUID, EvidenceModel] = {}
            if all_evidence_ids:
                stmt_ev = select(EvidenceModel).where(EvidenceModel.id.in_(list(all_evidence_ids)))
                ev_res = await session.execute(stmt_ev)
                for ev in ev_res.scalars().all():
                    evidence_map[ev.id] = ev

            # 6. Build SearchResultItem objects
            result_items: list[SearchResultItem] = []
            for score, item, _package in top_candidates:
                citations: list[EvidenceCitation] = []
                if item.evidence_ids:
                    for ev_id_raw in item.evidence_ids:
                        try:
                            ev_uuid = (
                                uuid.UUID(ev_id_raw) if isinstance(ev_id_raw, str) else ev_id_raw
                            )
                            if ev_uuid in evidence_map:
                                ev_model = evidence_map[ev_uuid]
                                citations.append(
                                    EvidenceCitation(
                                        evidence_id=ev_model.id,
                                        video_id=ev_model.video_id,
                                        start_seconds=float(ev_model.start_seconds)
                                        if ev_model.start_seconds is not None
                                        else None,
                                        end_seconds=float(ev_model.end_seconds)
                                        if ev_model.end_seconds is not None
                                        else None,
                                        snippet=(ev_model.content or "")[:300]
                                        if ev_model.content
                                        else None,
                                    )
                                )
                        except (ValueError, TypeError):
                            pass

                result_items.append(
                    SearchResultItem(
                        knowledge_id=item.id,
                        item_type=item.item_type.value
                        if hasattr(item.item_type, "value")
                        else str(item.item_type),
                        title=item.title,
                        content=item.content if isinstance(item.content, dict) else {},
                        confidence=float(item.confidence) if item.confidence is not None else 0.0,
                        score=round(score, 4),
                        evidence=citations,
                    )
                )

            return SearchResults(
                query=query.text,
                total_found=len(scored_candidates),
                results=result_items,
            )
