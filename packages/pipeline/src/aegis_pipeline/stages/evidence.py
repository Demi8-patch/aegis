"""Stage 3: Evidence Stage - Normalized evidence timeline extraction and DB persistence."""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.evidence import EvidenceModel
from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_database.repositories.evidence_repo import EvidenceRepository
from aegis_domain.enums import ArtifactType, EvidenceType
from aegis_domain.value_objects import ContentHash
from aegis_providers.normalizer import TranscriptNormalizer
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class EvidenceResult:
    """Result of the evidence stage."""

    video_id: uuid.UUID
    evidence_timeline_artifact_id: uuid.UUID
    evidence_ids: list[uuid.UUID]
    evidence_count: int


class EvidenceStage:
    """Stage 3: Extracts normalized timeline entries and persists evidence records."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
        schema_version: str = "1.0.0",
    ) -> None:
        self.session = session
        self.storage = storage
        self.schema_version = schema_version
        self.evidence_repo = EvidenceRepository(session)
        self.artifact_repo = ArtifactRepository(session)

    async def execute(
        self,
        video_id: uuid.UUID,
        transcript_artifact_id: uuid.UUID,
        metadata_artifact_id: uuid.UUID | None = None,
    ) -> EvidenceResult:
        """Extract and persist normalized evidence timeline for a video."""
        # 1. Fetch transcript artifact
        transcript_artifact = await self.artifact_repo.get_by_id(transcript_artifact_id)
        if not transcript_artifact:
            raise ValueError(f"Transcript artifact {transcript_artifact_id} not found")

        raw_transcript_bytes = await self.storage.retrieve(transcript_artifact.storage_uri)
        try:
            transcript_data = json.loads(raw_transcript_bytes.decode("utf-8"))
        except Exception:
            transcript_data = raw_transcript_bytes.decode("utf-8", errors="replace")

        # 2. Normalize captions
        if isinstance(transcript_data, dict):
            raw_subtitles = transcript_data.get("subtitles") or transcript_data
            is_auto = transcript_data.get("is_automatic", False)
            format_hint = transcript_data.get("format")
        else:
            raw_subtitles = transcript_data
            is_auto = False
            format_hint = None

        normalized_entries = TranscriptNormalizer.normalize(
            raw_data=raw_subtitles,
            format_hint=format_hint,
            is_automatic=is_auto,
        )

        # 3. Fetch metadata artifact for chapters/metadata evidence if provided
        metadata_dict: dict[str, Any] = {}
        if metadata_artifact_id:
            meta_artifact = await self.artifact_repo.get_by_id(metadata_artifact_id)
            if meta_artifact:
                raw_meta_bytes = await self.storage.retrieve(meta_artifact.storage_uri)
                try:
                    metadata_dict = json.loads(raw_meta_bytes.decode("utf-8"))
                except Exception:
                    pass

        evidence_models: list[EvidenceModel] = []

        # 4. Insert transcript evidence
        for entry in normalized_entries:
            evidence_id = uuid.uuid4()
            ev = EvidenceModel(
                id=evidence_id,
                video_id=video_id,
                artifact_id=transcript_artifact_id,
                evidence_type=EvidenceType.TRANSCRIPT,
                start_seconds=entry.start_seconds,
                end_seconds=entry.end_seconds,
                content=entry.text,
                confidence=entry.confidence,
                metadata_={
                    "source": entry.source,
                    **entry.metadata,
                },
                created_at=datetime.now(UTC),
            )
            self.session.add(ev)
            evidence_models.append(ev)

        # 5. Insert chapters evidence if present
        chapters = metadata_dict.get("chapters", [])
        if isinstance(chapters, list):
            for ch in chapters:
                if not isinstance(ch, dict):
                    continue
                start_sec = float(ch.get("start_time", 0.0))
                end_sec = float(ch.get("end_time", start_sec + 60.0))
                ch_title = str(ch.get("title", "Chapter"))
                ev_ch = EvidenceModel(
                    id=uuid.uuid4(),
                    video_id=video_id,
                    artifact_id=metadata_artifact_id or transcript_artifact_id,
                    evidence_type=EvidenceType.CHAPTER,
                    start_seconds=start_sec,
                    end_seconds=end_sec,
                    content=ch_title,
                    confidence=1.0,
                    metadata_={"chapter_info": ch},
                    created_at=datetime.now(UTC),
                )
                self.session.add(ev_ch)
                evidence_models.append(ev_ch)

        # 6. Insert metadata evidence if present
        if metadata_dict.get("description") or metadata_dict.get("title"):
            title = metadata_dict.get("title", "")
            desc = metadata_dict.get("description", "")
            ev_meta = EvidenceModel(
                id=uuid.uuid4(),
                video_id=video_id,
                artifact_id=metadata_artifact_id or transcript_artifact_id,
                evidence_type=EvidenceType.METADATA,
                start_seconds=0.0,
                end_seconds=0.0,
                content=f"Title: {title}\n\nDescription: {desc}".strip(),
                confidence=1.0,
                metadata_={"title": title},
                created_at=datetime.now(UTC),
            )
            self.session.add(ev_meta)
            evidence_models.append(ev_meta)

        await self.session.commit()

        # 7. Build and persist normalized EVIDENCE_TIMELINE artifact
        timeline_payload = [
            {
                "id": str(ev.id),
                "video_id": str(ev.video_id),
                "evidence_type": ev.evidence_type.value,
                "start_seconds": ev.start_seconds,
                "end_seconds": ev.end_seconds,
                "content": ev.content,
                "confidence": float(ev.confidence) if ev.confidence is not None else 1.0,
                "metadata": ev.metadata_,
            }
            for ev in evidence_models
        ]

        timeline_bytes = json.dumps(timeline_payload, sort_keys=True, default=str).encode("utf-8")
        timeline_hash = ContentHash.from_bytes(timeline_bytes).value

        existing = await self.artifact_repo.get_by_content_hash(
            artifact_type=ArtifactType.EVIDENCE_TIMELINE.value,
            content_hash=timeline_hash,
            schema_version=self.schema_version,
        )
        if existing:
            timeline_artifact_id = existing.id
        else:
            storage_uri, c_hash, size_bytes = await self.storage.store(
                data=timeline_bytes,
                content_hash=timeline_hash,
                mime_type="application/json",
            )
            timeline_artifact = ArtifactModel(
                id=uuid.uuid4(),
                artifact_type=ArtifactType.EVIDENCE_TIMELINE.value,
                content_hash=c_hash,
                storage_uri=storage_uri,
                mime_type="application/json",
                size_bytes=size_bytes,
                schema_version=self.schema_version,
                producer_stage="EVIDENCE",
                created_at=datetime.now(UTC),
            )
            await self.artifact_repo.create(timeline_artifact)
            timeline_artifact_id = timeline_artifact.id
            await self.session.commit()

        return EvidenceResult(
            video_id=video_id,
            evidence_timeline_artifact_id=timeline_artifact_id,
            evidence_ids=[ev.id for ev in evidence_models],
            evidence_count=len(evidence_models),
        )
