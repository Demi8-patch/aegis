"""Stage 4: Segmentation Stage - Deterministic semantic window segmentation over evidence timeline."""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_domain.enums import ArtifactType, EvidenceType
from aegis_domain.value_objects import ContentHash
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class SegmentInfo:
    """Deterministic segment window."""

    segment_id: str
    start_seconds: float
    end_seconds: float
    evidence_ids: list[str]
    token_estimate: int
    text_content: str
    segmentation_version: str


@dataclass
class SegmentationResult:
    """Result of the segmentation stage."""

    video_id: uuid.UUID
    segment_map_artifact_id: uuid.UUID
    segments: list[SegmentInfo]


class SegmentationStage:
    """Stage 4: Produces deterministic semantic window segments from evidence timeline."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
        segmentation_version: str = "1.0.0",
        target_tokens: int = 500,
        max_duration_seconds: float = 300.0,
        schema_version: str = "1.0.0",
    ) -> None:
        self.session = session
        self.storage = storage
        self.segmentation_version = segmentation_version
        self.target_tokens = target_tokens
        self.max_duration_seconds = max_duration_seconds
        self.schema_version = schema_version
        self.artifact_repo = ArtifactRepository(session)

    @classmethod
    def estimate_tokens(cls, text: str) -> int:
        """Estimate token count (approx 1 token per 4 chars or 0.75 words)."""
        if not text:
            return 0
        return max(1, len(text.split()) * 4 // 3)

    def segment_timeline(
        self,
        timeline_entries: list[dict[str, Any]],
    ) -> list[SegmentInfo]:
        """Deterministically segment evidence timeline into windows."""
        # Filter to transcript / audio_transcript entries
        transcript_entries = [
            e
            for e in timeline_entries
            if e.get("evidence_type")
            in (EvidenceType.TRANSCRIPT.value, EvidenceType.AUDIO_TRANSCRIPT.value)
            and e.get("content")
        ]

        if not transcript_entries:
            # If no transcript cues (e.g. metadata only), use all available entries
            transcript_entries = [e for e in timeline_entries if e.get("content")]

        if not transcript_entries:
            return []

        segments: list[SegmentInfo] = []
        current_ev_ids: list[str] = []
        current_texts: list[str] = []
        current_start: float = float(transcript_entries[0].get("start_seconds") or 0.0)
        current_end: float = current_start
        current_tokens: int = 0
        seg_idx: int = 0

        for entry in transcript_entries:
            ev_id = str(entry.get("id"))
            text = str(entry.get("content", "")).strip()
            if not text:
                continue

            start_sec = float(entry.get("start_seconds") or 0.0)
            end_sec = float(entry.get("end_seconds") or start_sec)
            tokens = self.estimate_tokens(text)

            # Check if segment should be flushed
            should_flush = current_texts and (
                (current_tokens + tokens > self.target_tokens)
                or (end_sec - current_start > self.max_duration_seconds)
            )

            if should_flush:
                seg_id = f"seg_{seg_idx:04d}"
                full_text = " ".join(current_texts)
                segments.append(
                    SegmentInfo(
                        segment_id=seg_id,
                        start_seconds=round(current_start, 3),
                        end_seconds=round(current_end, 3),
                        evidence_ids=list(current_ev_ids),
                        token_estimate=self.estimate_tokens(full_text),
                        text_content=full_text,
                        segmentation_version=self.segmentation_version,
                    )
                )
                seg_idx += 1
                current_ev_ids = []
                current_texts = []
                current_start = start_sec
                current_tokens = 0

            current_ev_ids.append(ev_id)
            current_texts.append(text)
            current_end = max(current_end, end_sec)
            current_tokens += tokens

        # Flush remaining entries
        if current_texts:
            seg_id = f"seg_{seg_idx:04d}"
            full_text = " ".join(current_texts)
            segments.append(
                SegmentInfo(
                    segment_id=seg_id,
                    start_seconds=round(current_start, 3),
                    end_seconds=round(current_end, 3),
                    evidence_ids=list(current_ev_ids),
                    token_estimate=self.estimate_tokens(full_text),
                    text_content=full_text,
                    segmentation_version=self.segmentation_version,
                )
            )

        return segments

    async def execute(
        self,
        video_id: uuid.UUID,
        evidence_timeline_artifact_id: uuid.UUID,
    ) -> SegmentationResult:
        """Execute deterministic segmentation over evidence timeline."""
        timeline_artifact = await self.artifact_repo.get_by_id(evidence_timeline_artifact_id)
        if not timeline_artifact:
            raise ValueError(
                f"Evidence timeline artifact {evidence_timeline_artifact_id} not found"
            )

        raw_timeline_bytes = await self.storage.retrieve(timeline_artifact.storage_uri)
        timeline_entries = json.loads(raw_timeline_bytes.decode("utf-8"))

        segments = self.segment_timeline(timeline_entries)

        # Build segment map payload
        segment_payload = [
            {
                "segment_id": s.segment_id,
                "start_seconds": s.start_seconds,
                "end_seconds": s.end_seconds,
                "evidence_ids": s.evidence_ids,
                "token_estimate": s.token_estimate,
                "text_content": s.text_content,
                "segmentation_version": s.segmentation_version,
            }
            for s in segments
        ]

        payload_bytes = json.dumps(segment_payload, sort_keys=True).encode("utf-8")
        content_hash = ContentHash.from_bytes(payload_bytes).value

        existing = await self.artifact_repo.get_by_content_hash(
            artifact_type=ArtifactType.SEGMENT_MAP.value,
            content_hash=content_hash,
            schema_version=self.schema_version,
        )
        if existing:
            segment_artifact_id = existing.id
        else:
            storage_uri, c_hash, size_bytes = await self.storage.store(
                data=payload_bytes,
                content_hash=content_hash,
                mime_type="application/json",
            )
            seg_artifact = ArtifactModel(
                id=uuid.uuid4(),
                artifact_type=ArtifactType.SEGMENT_MAP.value,
                content_hash=c_hash,
                storage_uri=storage_uri,
                mime_type="application/json",
                size_bytes=size_bytes,
                schema_version=self.schema_version,
                producer_stage="SEGMENT",
                created_at=datetime.now(UTC),
            )
            await self.artifact_repo.create(seg_artifact)
            await self.session.commit()
            segment_artifact_id = seg_artifact.id

        return SegmentationResult(
            video_id=video_id,
            segment_map_artifact_id=segment_artifact_id,
            segments=segments,
        )
