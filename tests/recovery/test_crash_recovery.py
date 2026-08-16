"""Recovery test suite: Injected worker crash simulation and reconciliation."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.audit import AuditEventModel
from aegis_database.models.idempotency import IdempotencyRecordModel
from aegis_database.models.review import ReviewTaskModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.stage import StageRunModel
from aegis_database.models.video import VideoModel
from aegis_database.repositories.idempotency_repo import IdempotencyRepository
from aegis_domain.enums import (
    AuditEventType,
    IdempotencyStatus,
    ProcessingRunStatus,
    ReviewTaskStatus,
    SourceStatus,
    SourceType,
    StageRunStatus,
)
from aegis_domain.value_objects import OperationKey
from aegis_pipeline.idempotency import IdempotencyEngine
from aegis_pipeline.reconciler import ReconcilerService
from aegis_storage.memory import MemoryStorageBackend


@pytest.mark.asyncio
async def test_worker_crash_and_reconciler_recovery(
    db_session: AsyncSession, storage_backend: MemoryStorageBackend
):
    """Simulate a worker crash during pipeline execution and verify reconciler heals the state."""
    past_time = datetime.now(UTC) - timedelta(minutes=15)

    # 1. Setup Source, Video, ProcessingRun
    source = SourceModel(
        id=uuid.uuid4(),
        source_type=SourceType.YOUTUBE,
        external_id="ext_crash_test",
        url="https://youtube.com/playlist?list=PL_crash_test",
    )
    video = VideoModel(
        id=uuid.uuid4(),
        source_id=source.id,
        external_video_id="vid_crash_1",
        url="https://youtube.com/watch?v=vid_crash_1",
        title="Crash Test Video",
        source_status=SourceStatus.AVAILABLE,
    )
    run = ProcessingRunModel(
        id=uuid.uuid4(),
        video_id=video.id,
        source_fingerprint="fp_crash_test",
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        status=ProcessingRunStatus.RUNNING,
    )
    db_session.add_all([source, video, run])
    await db_session.commit()

    # 2. Simulate Worker 1 acquiring lease on StageRun and IdempotencyRecord, then crashing
    op_key = OperationKey(
        source_fingerprint="fp_crash_test",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_crash_test",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
    ).value

    crashed_stage_run = StageRunModel(
        id=uuid.uuid4(),
        processing_run_id=run.id,
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        status=StageRunStatus.RUNNING,
        worker_id="crashed-worker-node-42",
        lease_expires_at=past_time,
        started_at=past_time - timedelta(minutes=5),
        attempt_count=1,
    )
    crashed_idemp = IdempotencyRecordModel(
        id=uuid.uuid4(),
        operation_key=op_key,
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        source_fingerprint="fp_crash_test",
        config_hash="cfg_crash_test",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        status=IdempotencyStatus.ACTIVE,
        worker_id="crashed-worker-node-42",
        lease_expires_at=past_time,
        heartbeat_at=past_time,
        attempt_count=1,
    )
    db_session.add_all([crashed_stage_run, crashed_idemp])
    await db_session.commit()

    # 3. Run ReconcilerService
    reconciler = ReconcilerService(db_session, storage_backend=storage_backend)
    report = await reconciler.run_full_reconciliation()

    assert report.recovered_idempotency_leases >= 1
    assert report.recovered_stage_runs >= 1

    # Verify state transitions to FAILED_RETRYABLE with diagnostics
    assert crashed_idemp.status == IdempotencyStatus.FAILED_RETRYABLE
    assert crashed_idemp.error_code == "LEASE_EXPIRED"
    assert crashed_idemp.lease_expires_at is None

    assert crashed_stage_run.status == StageRunStatus.FAILED_RETRYABLE
    assert crashed_stage_run.error_code == "WORKER_LEASE_EXPIRED"
    assert crashed_stage_run.lease_expires_at is None

    # Verify audit logs recorded
    stmt_audit = select(AuditEventModel).where(
        AuditEventModel.event_type == AuditEventType.RECONCILIATION_ACTION
    )
    audit_res = await db_session.execute(stmt_audit)
    audit_events = audit_res.scalars().all()
    assert len(audit_events) >= 2

    # 4. Verify a new worker (Worker 2) can now safely acquire the lease and complete execution
    engine = IdempotencyEngine(db_session)
    artifact_id = uuid.uuid4()

    # Create dummy artifact
    art = ArtifactModel(
        id=artifact_id,
        artifact_type="KNOWLEDGE_STRUCTURE",
        content_hash="a" * 64,
        storage_uri="s3://aegis-artifacts/test.json",
        mime_type="application/json",
        size_bytes=1024,
        schema_version="1.0.0",
        producer_stage="STRUCTURE",
    )
    db_session.add(art)
    await db_session.commit()

    async def execute_recovery_work():
        return artifact_id, {"recovered_concepts": 3}

    res = await engine.execute_idempotent(
        source_fingerprint="fp_crash_test",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_crash_test",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        worker_id="healthy-worker-node-99",
        execute_fn=execute_recovery_work,
    )

    assert res.cached is False
    assert res.result_artifact_id == artifact_id

    # Verify idempotency record is now COMPLETED
    idemp_repo = IdempotencyRepository(db_session)
    updated_rec = await idemp_repo.get_by_operation_key(op_key)
    assert updated_rec is not None
    assert updated_rec.status == IdempotencyStatus.COMPLETED
    assert updated_rec.worker_id == "healthy-worker-node-99"
    assert updated_rec.attempt_count == 2


@pytest.mark.asyncio
async def test_reconciler_missing_artifact_detection(
    db_session: AsyncSession, storage_backend: MemoryStorageBackend
):
    """Verify reconciler detects records referencing missing storage artifacts and files review tasks."""
    missing_art_id = uuid.uuid4()
    missing_uri = "s3://aegis-artifacts/non_existent_file.json"

    # Artifact is in DB metadata but not stored in storage_backend
    art = ArtifactModel(
        id=missing_art_id,
        artifact_type="TRANSCRIPT",
        content_hash="b" * 64,
        storage_uri=missing_uri,
        mime_type="application/json",
        size_bytes=2048,
        schema_version="1.0.0",
        producer_stage="EVIDENCE",
    )
    db_session.add(art)
    await db_session.commit()

    reconciler = ReconcilerService(db_session, storage_backend=storage_backend)
    missing_detected, tasks_created = await reconciler.reconcile_missing_artifacts()

    assert missing_detected >= 1
    assert tasks_created >= 1

    # Verify review task created with PENDING status
    stmt_review = select(ReviewTaskModel).where(
        ReviewTaskModel.entity_id == missing_art_id,
        ReviewTaskModel.status == ReviewTaskStatus.PENDING,
    )
    res = await db_session.execute(stmt_review)
    task = res.scalar_one_or_none()
    assert task is not None
    assert "Missing storage artifact" in task.reason
