"""Unit tests for Pydantic v2 schemas."""

import uuid

from aegis_domain.enums import (
    EvidenceType,
    KnowledgeItemType,
    SourceStatus,
    SourceType,
    ValidationStatus,
)
from aegis_schemas import (
    ArtifactCreate,
    EvidenceCreate,
    KnowledgeItemCreate,
    SourceCreate,
    VideoCreate,
)


def test_source_schemas():
    """Test source schema creation and serialization."""
    src_in = SourceCreate(
        source_type=SourceType.YOUTUBE,
        external_id="PLxyz123",
        url="https://youtube.com/playlist?list=PLxyz123",
        title="Python Deep Dive",
    )
    assert src_in.source_type == SourceType.YOUTUBE
    assert src_in.id is not None


def test_video_schemas():
    """Test video schema creation."""
    vid_in = VideoCreate(
        source_id=uuid.uuid4(),
        external_video_id="video_abc",
        url="https://youtube.com/watch?v=video_abc",
        source_status=SourceStatus.AVAILABLE,
        title="Intro to Concurrency",
        duration_seconds=640,
    )
    assert vid_in.duration_seconds == 640


def test_knowledge_package_schemas():
    """Test knowledge package and item schemas."""
    pkg_id = uuid.uuid4()
    item_in = KnowledgeItemCreate(
        package_id=pkg_id,
        item_type=KnowledgeItemType.CONCEPT,
        title="Async Event Loop",
        content={"definition": "Central execution loop for async coroutines"},
        confidence=0.95,
        validation_status=ValidationStatus.VALID,
    )
    assert item_in.item_type == KnowledgeItemType.CONCEPT
    assert item_in.confidence == 0.95


def test_artifact_and_evidence_schemas():
    """Test artifact and evidence schemas."""
    art_id = uuid.uuid4()
    art_in = ArtifactCreate(
        artifact_type="TRANSCRIPT",
        content_hash="b" * 64,
        storage_uri="s3://aegis-artifacts/artifacts/sha256/bb/" + "b" * 64,
        mime_type="application/json",
        size_bytes=1024,
        schema_version="1.0.0",
        producer_stage="ACQUIRE",
    )
    assert art_in.size_bytes == 1024

    ev_in = EvidenceCreate(
        video_id=uuid.uuid4(),
        artifact_id=art_id,
        evidence_type=EvidenceType.TRANSCRIPT,
        start_seconds=12.0,
        end_seconds=45.0,
        content="Here we initialize the event loop...",
        confidence=0.98,
    )
    assert ev_in.start_seconds == 12.0
