"""Unit tests for pure Python domain entities and value objects."""

import uuid

import pytest

from aegis_domain.entities import (
    KnowledgePackage,
    Source,
    Video,
)
from aegis_domain.enums import (
    KnowledgePackageStatus,
    SourceStatus,
    SourceType,
)
from aegis_domain.value_objects import (
    ConfidenceScore,
    ContentHash,
    OperationKey,
    TimeRange,
)


def test_content_hash_validation():
    """Verify ContentHash format enforcement."""
    valid_hash = "a" * 64
    ch = ContentHash(valid_hash)
    assert ch.value == valid_hash
    assert ch.storage_prefix == "aa"
    assert ch.storage_path == f"artifacts/sha256/aa/{valid_hash}"

    with pytest.raises(ValueError):
        ContentHash("invalid-hash")

    # from bytes
    computed = ContentHash.from_bytes(b"hello world")
    assert len(computed.value) == 64


def test_operation_key_calculation():
    """Verify deterministic calculation of OperationKey."""
    key1 = OperationKey(
        source_fingerprint="fp123",
        stage_name="EXTRACT",
        stage_version="1.0.0",
        config_hash="cfg456",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
    )
    key2 = OperationKey(
        source_fingerprint="fp123",
        stage_name="EXTRACT",
        stage_version="1.0.0",
        config_hash="cfg456",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
    )
    assert key1.value == key2.value
    assert str(key1) == key1.value
    assert len(key1.value) == 64


def test_time_range_validation():
    """Verify TimeRange boundaries and duration."""
    tr = TimeRange(start_seconds=10.5, end_seconds=25.0)
    assert tr.duration == 14.5

    with pytest.raises(ValueError):
        TimeRange(start_seconds=-1.0, end_seconds=10.0)

    with pytest.raises(ValueError):
        TimeRange(start_seconds=30.0, end_seconds=10.0)


def test_confidence_score_validation():
    """Verify ConfidenceScore boundary [0.0, 1.0]."""
    cs = ConfidenceScore(0.85)
    assert cs.value == 0.85

    with pytest.raises(ValueError):
        ConfidenceScore(-0.1)

    with pytest.raises(ValueError):
        ConfidenceScore(1.1)


def test_domain_entities_instantiation():
    """Verify clean instantiation of pure Python domain dataclasses."""
    source_id = uuid.uuid4()
    source = Source(
        id=source_id,
        source_type=SourceType.YOUTUBE,
        external_id="PL123",
        url="https://youtube.com/playlist?list=PL123",
        title="Test Playlist Source",
    )
    assert source.id == source_id
    assert source.source_type == SourceType.YOUTUBE

    video_id = uuid.uuid4()
    video = Video(
        id=video_id,
        source_id=source_id,
        external_video_id="vid_001",
        url="https://youtube.com/watch?v=vid_001",
        source_status=SourceStatus.AVAILABLE,
        title="Lesson 1",
    )
    assert video.external_video_id == "vid_001"

    pkg_id = uuid.uuid4()
    pkg = KnowledgePackage(
        id=pkg_id,
        video_id=video_id,
        processing_run_id=uuid.uuid4(),
        source_fingerprint="sha256_fp",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
    )
    assert pkg.status == KnowledgePackageStatus.DRAFT
    assert pkg.package_version == 1
