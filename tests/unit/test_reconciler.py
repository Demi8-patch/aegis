"""Unit tests for reconciler detecting broken and expired states."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.idempotency import IdempotencyRecordModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.stage import StageRunModel
from aegis_database.models.video import VideoModel
from aegis_domain.enums import (
    IdempotencyStatus,
    ProcessingRunStatus,
    SourceStatus,
    SourceType,
    StageRunStatus,
)
from aegis_pipeline.reconciler import ReconcilerService
from aegis_storage.memory import MemoryStorageBackend


@pytest.mark.asyncio
async def test_reconciler_resets_expired_leases(
    db_session: AsyncSession, storage_backend: MemoryStorageBackend
):
    """Verify reconciler finds expired worker leases and resets them to FAILED_RETRYABLE."""
    past_time = datetime.now(UTC) - timedelta(minutes=10)

    # Expired idempotency record
    idemp_rec = IdempotencyRecordModel(
        id=uuid.uuid4(),
        operation_key="op_expired_" + uuid.uuid4().hex,
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        source_fingerprint="fp_old",
        config_hash="cfg_old",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        status=IdempotencyStatus.ACTIVE,
        worker_id="dead-worker",
        lease_expires_at=past_time,
    )
    db_session.add(idemp_rec)

    # Source, Video, Run, Stage
    src = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="ext_src",
        url="https://youtube.com",
    )
    vid = VideoModel(
        id=uuid.uuid4(),
        source_id=src.id,
        external_video_id="ext_vid",
        url="https://youtube.com/watch?v=ext_vid",
        source_status=SourceStatus.AVAILABLE,
    )
    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=vid.id,
        source_fingerprint="fp_old",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        status=ProcessingRunStatus.RUNNING,
    )
    stage = StageRunModel(
        id=uuid.uuid4(),
        processing_run_id=run.id,
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        status=StageRunStatus.RUNNING,
        worker_id="dead-worker",
        lease_expires_at=past_time,
    )
    db_session.add_all([src, vid, run, stage])
    await db_session.commit()

    reconciler = ReconcilerService(db_session, storage_backend=storage_backend)
    report = await reconciler.run_full_reconciliation()

    assert report.recovered_idempotency_leases >= 1
    assert report.recovered_stage_runs >= 1
    assert idemp_rec.status == IdempotencyStatus.FAILED_RETRYABLE
    assert stage.status == StageRunStatus.FAILED_RETRYABLE
