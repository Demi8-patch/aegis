"""Stage 5: Extraction Stage - Structured knowledge extraction from segmented evidence."""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_domain.enums import ArtifactType
from aegis_domain.value_objects import ContentHash
from aegis_providers.interfaces import KnowledgeExtractor
from aegis_providers.openai_extractor import SYSTEM_POLICY_PROMPT
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class ExtractionResult:
    """Result of the extraction stage."""

    video_id: uuid.UUID
    raw_extraction_artifact_id: uuid.UUID
    normalized_extraction_artifact_id: uuid.UUID
    extracted_data: dict[str, Any]


class ExtractionStage:
    """Stage 5: Extracts structured knowledge items from evidence segments using an LLM provider."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
        extractor: KnowledgeExtractor,
        system_policy: str = SYSTEM_POLICY_PROMPT,
        schema_version: str = "1.0.0",
    ) -> None:
        self.session = session
        self.storage = storage
        self.extractor = extractor
        self.system_policy = system_policy
        self.schema_version = schema_version
        self.artifact_repo = ArtifactRepository(session)

    async def execute(
        self,
        video_id: uuid.UUID,
        segment_map_artifact_id: uuid.UUID,
    ) -> ExtractionResult:
        """Extract structured knowledge across all segments in the segment map."""
        segment_artifact = await self.artifact_repo.get_by_id(segment_map_artifact_id)
        if not segment_artifact:
            raise ValueError(f"Segment map artifact {segment_map_artifact_id} not found")

        raw_seg_bytes = await self.storage.retrieve(segment_artifact.storage_uri)
        segments: list[dict[str, Any]] = json.loads(raw_seg_bytes.decode("utf-8"))

        raw_extractions: list[dict[str, Any]] = []

        all_concepts: list[dict[str, Any]] = []
        all_facts: list[dict[str, Any]] = []
        all_procedures: list[dict[str, Any]] = []
        all_rules: list[dict[str, Any]] = []
        all_examples: list[dict[str, Any]] = []
        all_prerequisites: list[dict[str, Any]] = []
        all_outcomes: list[dict[str, Any]] = []
        all_relationships: list[dict[str, Any]] = []
        merged_summary: dict[str, Any] = {}
        merged_classification: dict[str, Any] = {}

        for segment in segments:
            evidence_text = segment.get("text_content", "")
            seg_meta = {
                "segment_id": segment.get("segment_id"),
                "start_seconds": segment.get("start_seconds"),
                "end_seconds": segment.get("end_seconds"),
                "evidence_ids": segment.get("evidence_ids", []),
            }

            extracted = await self.extractor.extract_knowledge(
                evidence_content=evidence_text,
                segment_metadata=seg_meta,
                system_policy=self.system_policy,
            )

            raw_extractions.append(
                {
                    "segment_id": segment.get("segment_id"),
                    "raw_output": extracted,
                }
            )

            # Accumulate extracted items with segment context attached
            for item in extracted.get("concepts", []):
                item["_segment"] = seg_meta
                all_concepts.append(item)

            for item in extracted.get("facts", []):
                item["_segment"] = seg_meta
                all_facts.append(item)

            for item in extracted.get("procedures", []):
                item["_segment"] = seg_meta
                all_procedures.append(item)

            for item in extracted.get("rules", []):
                item["_segment"] = seg_meta
                all_rules.append(item)

            for item in extracted.get("examples", []):
                item["_segment"] = seg_meta
                all_examples.append(item)

            for item in extracted.get("prerequisites", []):
                item["_segment"] = seg_meta
                all_prerequisites.append(item)

            for item in extracted.get("outcomes", []):
                item["_segment"] = seg_meta
                all_outcomes.append(item)

            for item in extracted.get("relationships", []):
                item["_segment"] = seg_meta
                all_relationships.append(item)

            if not merged_summary and extracted.get("summary"):
                merged_summary = extracted["summary"]
            if not merged_classification and extracted.get("classification"):
                merged_classification = extracted["classification"]

        normalized_data = {
            "summary": merged_summary or {"brief": "Knowledge compilation summary"},
            "classification": merged_classification or {"domain": "Instructional"},
            "concepts": all_concepts,
            "facts": all_facts,
            "procedures": all_procedures,
            "rules": all_rules,
            "examples": all_examples,
            "prerequisites": all_prerequisites,
            "outcomes": all_outcomes,
            "relationships": all_relationships,
        }

        # 1. Save RAW_EXTRACTION artifact
        raw_bytes = json.dumps(raw_extractions, sort_keys=True, default=str).encode("utf-8")
        raw_hash = ContentHash.from_bytes(raw_bytes).value
        existing_raw = await self.artifact_repo.get_by_content_hash(
            artifact_type=ArtifactType.RAW_EXTRACTION.value,
            content_hash=raw_hash,
            schema_version=self.schema_version,
        )
        if existing_raw:
            raw_artifact_id = existing_raw.id
        else:
            storage_uri, c_hash, size_bytes = await self.storage.store(
                data=raw_bytes,
                content_hash=raw_hash,
                mime_type="application/json",
            )
            raw_art = ArtifactModel(
                id=uuid.uuid4(),
                artifact_type=ArtifactType.RAW_EXTRACTION.value,
                content_hash=c_hash,
                storage_uri=storage_uri,
                mime_type="application/json",
                size_bytes=size_bytes,
                schema_version=self.schema_version,
                producer_stage="EXTRACT",
                created_at=datetime.now(UTC),
            )
            await self.artifact_repo.create(raw_art)
            raw_artifact_id = raw_art.id

        # 2. Save NORMALIZED_EXTRACTION artifact
        norm_bytes = json.dumps(normalized_data, sort_keys=True, default=str).encode("utf-8")
        norm_hash = ContentHash.from_bytes(norm_bytes).value
        existing_norm = await self.artifact_repo.get_by_content_hash(
            artifact_type=ArtifactType.NORMALIZED_EXTRACTION.value,
            content_hash=norm_hash,
            schema_version=self.schema_version,
        )
        if existing_norm:
            norm_artifact_id = existing_norm.id
        else:
            storage_uri, c_hash, size_bytes = await self.storage.store(
                data=norm_bytes,
                content_hash=norm_hash,
                mime_type="application/json",
            )
            norm_art = ArtifactModel(
                id=uuid.uuid4(),
                artifact_type=ArtifactType.NORMALIZED_EXTRACTION.value,
                content_hash=c_hash,
                storage_uri=storage_uri,
                mime_type="application/json",
                size_bytes=size_bytes,
                schema_version=self.schema_version,
                producer_stage="EXTRACT",
                created_at=datetime.now(UTC),
            )
            await self.artifact_repo.create(norm_art)
            norm_artifact_id = norm_art.id

        await self.session.commit()

        return ExtractionResult(
            video_id=video_id,
            raw_extraction_artifact_id=raw_artifact_id,
            normalized_extraction_artifact_id=norm_artifact_id,
            extracted_data=normalized_data,
        )
