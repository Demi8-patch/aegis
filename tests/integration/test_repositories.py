"""Integration tests for repository layer implementations."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models import (
    PlaylistMembershipModel,
    PlaylistModel,
    SourceModel,
    VideoModel,
)
from aegis_database.repositories import (
    AuditEventRepository,
    IdempotencyRepository,
    PlaylistMembershipRepository,
    PlaylistRepository,
    SourceRepository,
    VideoRepository,
)
from aegis_domain.enums import (
    AuditEventType,
    SourceStatus,
    SourceType,
)


@pytest.mark.asyncio
async def test_source_and_playlist_repositories(db_session: AsyncSession):
    """Test SourceRepository, PlaylistRepository, PlaylistMembershipRepository, VideoRepository."""
    src_repo = SourceRepository(db_session)
    pl_repo = PlaylistRepository(db_session)
    pm_repo = PlaylistMembershipRepository(db_session)
    vid_repo = VideoRepository(db_session)

    # Create Source
    source = await src_repo.create(
        SourceModel(
            id=uuid.uuid4(),
            source_type=SourceType.YOUTUBE,
            external_id="PL_learn_rust",
            url="https://youtube.com/playlist?list=PL_learn_rust",
            title="Learn Rust In 30 Days",
        )
    )

    found_src = await src_repo.get_by_external_id(SourceType.YOUTUBE, "PL_learn_rust")
    assert found_src is not None
    assert found_src.id == source.id

    # Create Playlist & Video
    playlist = await pl_repo.create(
        PlaylistModel(
            id=uuid.uuid4(),
            source_id=source.id,
            external_playlist_id="PL_learn_rust",
            url=source.url,
            title=source.title,
        )
    )

    video = await vid_repo.create(
        VideoModel(
            id=uuid.uuid4(),
            source_id=source.id,
            external_video_id="rust_01",
            url="https://youtube.com/watch?v=rust_01",
            source_status=SourceStatus.AVAILABLE,
            title="Rust Ownership",
        )
    )

    # Membership
    await pm_repo.create(
        PlaylistMembershipModel(
            id=uuid.uuid4(),
            playlist_id=playlist.id,
            video_id=video.id,
            position=1,
        )
    )

    vids = await pm_repo.list_videos_for_playlist(playlist.id)
    assert len(vids) == 1
    assert vids[0][1].external_video_id == "rust_01"


@pytest.mark.asyncio
async def test_idempotency_and_audit_repositories(db_session: AsyncSession):
    """Test IdempotencyRepository and AuditEventRepository."""
    idemp_repo = IdempotencyRepository(db_session)
    audit_repo = AuditEventRepository(db_session)

    op_key = "op_test_repo_" + uuid.uuid4().hex

    # Acquire lease
    rec = await idemp_repo.acquire_lease(
        operation_key=op_key,
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        source_fingerprint="fp123",
        config_hash="cfg123",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        worker_id="worker-A",
        lease_duration_seconds=300,
    )
    assert rec.worker_id == "worker-A"

    # Heartbeat
    hb_rec = await idemp_repo.heartbeat(op_key, worker_id="worker-A", extension_seconds=600)
    assert hb_rec.lease_expires_at is not None

    # Complete
    completed = await idemp_repo.complete_operation(op_key, worker_id="worker-A")
    assert completed.status.value == "COMPLETED"

    # Audit event logging
    event = await audit_repo.log_event(
        event_type=AuditEventType.STAGE_COMPLETED,
        entity_type="StageRun",
        entity_id=uuid.uuid4(),
        actor="worker-A",
        payload={"operation_key": op_key},
    )
    assert event.event_type == AuditEventType.STAGE_COMPLETED
