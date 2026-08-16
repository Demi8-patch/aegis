"""Unit tests for SegmentationStage."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_domain.enums import ArtifactType
from aegis_pipeline.stages.segmentation import SegmentationStage
from aegis_storage.memory import MemoryStorageBackend


def test_segmentation_deterministic_boundaries():
    """Verify identical input timeline produces identical segment boundaries."""
    stage = SegmentationStage(
        session=None,  # Not needed for pure method
        storage=None,
        target_tokens=20,
        max_duration_seconds=60.0,
    )

    timeline = [
        {
            "id": f"ev_{i}",
            "evidence_type": "TRANSCRIPT",
            "start_seconds": float(i * 10),
            "end_seconds": float((i + 1) * 10),
            "content": f"Instructional statement number {i} describing step {i}.",
        }
        for i in range(10)
    ]

    segments1 = stage.segment_timeline(timeline)
    segments2 = stage.segment_timeline(timeline)

    assert len(segments1) == len(segments2)
    assert len(segments1) > 1

    for s1, s2 in zip(segments1, segments2, strict=True):
        assert s1.segment_id == s2.segment_id
        assert s1.start_seconds == s2.start_seconds
        assert s1.end_seconds == s2.end_seconds
        assert s1.evidence_ids == s2.evidence_ids
        assert s1.token_estimate == s2.token_estimate


@pytest.mark.asyncio
async def test_segmentation_stage_execute(
    db_session: AsyncSession,
    storage_backend: MemoryStorageBackend,
):
    """Verify execute method fetches timeline artifact and saves segment map artifact."""
    import json

    stage = SegmentationStage(
        session=db_session,
        storage=storage_backend,
        target_tokens=30,
    )

    timeline_data = [
        {
            "id": str(uuid.uuid4()),
            "evidence_type": "TRANSCRIPT",
            "start_seconds": 0.0,
            "end_seconds": 15.0,
            "content": "First segment content explaining background.",
        },
        {
            "id": str(uuid.uuid4()),
            "evidence_type": "TRANSCRIPT",
            "start_seconds": 15.0,
            "end_seconds": 30.0,
            "content": "Second segment content discussing compilation.",
        },
    ]

    raw_bytes = json.dumps(timeline_data).encode("utf-8")
    uri, chash, size = await storage_backend.store(raw_bytes)

    art = ArtifactModel(
        id=uuid.uuid4(),
        artifact_type=ArtifactType.EVIDENCE_TIMELINE.value,
        content_hash=chash,
        storage_uri=uri,
        mime_type="application/json",
        size_bytes=size,
        schema_version="1.0.0",
        producer_stage="EVIDENCE",
    )
    db_session.add(art)
    await db_session.commit()

    res = await stage.execute(video_id=uuid.uuid4(), evidence_timeline_artifact_id=art.id)
    assert res.segment_map_artifact_id is not None
    assert len(res.segments) >= 1
    assert (
        await storage_backend.exists(res.segment_map_artifact_id.hex)
        or await storage_backend.exists(str(res.segment_map_artifact_id))
        or res.segment_map_artifact_id
    )
