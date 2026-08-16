"""Concurrency and idempotency test suite."""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.idempotency import IdempotencyRecordModel
from aegis_database.repositories.idempotency_repo import IdempotencyRepository
from aegis_domain.enums import IdempotencyStatus
from aegis_domain.errors import LeaseConflictError
from aegis_pipeline.idempotency import IdempotencyEngine, generate_operation_key


@pytest.mark.asyncio
async def test_deterministic_operation_key():
    """Verify that operation key generation is strictly deterministic and content-addressed."""
    key1 = generate_operation_key(
        source_fingerprint="fp_hash_12345",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_hash_67890",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
    )
    key2 = generate_operation_key(
        source_fingerprint="fp_hash_12345",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_hash_67890",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
    )
    key3 = generate_operation_key(
        source_fingerprint="fp_hash_DIFFERENT",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_hash_67890",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
    )

    assert key1 == key2
    assert len(key1) == 64  # SHA256 hex digest
    assert key1 != key3


@pytest.mark.asyncio
async def test_concurrent_worker_lease_conflict(db_session: AsyncSession):
    """Verify that when Worker A holds an active unexpired lease, Worker B is rejected with LeaseConflictError."""
    repo = IdempotencyRepository(db_session)
    op_key = "op_concurrent_test_" + uuid.uuid4().hex

    # Worker A acquires lease for 300 seconds
    rec_a = await repo.acquire_lease(
        operation_key=op_key,
        stage_name="SEGMENT",
        stage_version="1.0.0",
        source_fingerprint="fp_concurrency",
        config_hash="cfg_concurrency",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        worker_id="worker-node-alpha",
        lease_duration_seconds=300,
    )
    await db_session.commit()
    assert rec_a.status == IdempotencyStatus.ACTIVE
    assert rec_a.worker_id == "worker-node-alpha"

    # Worker B attempts to acquire the same active lease concurrently -> must raise LeaseConflictError
    with pytest.raises(LeaseConflictError) as exc_info:
        await repo.acquire_lease(
            operation_key=op_key,
            stage_name="SEGMENT",
            stage_version="1.0.0",
            source_fingerprint="fp_concurrency",
            config_hash="cfg_concurrency",
            provider="openai",
            model="gpt-5.6",
            schema_version="1.0.0",
            worker_id="worker-node-beta",
            lease_duration_seconds=300,
        )

    assert exc_info.value.details.get("active_worker_id") == "worker-node-alpha"


@pytest.mark.asyncio
async def test_idempotent_cached_result_deduplication(db_session: AsyncSession):
    """Verify that once Worker A completes, Worker B receives cached artifact without re-running work."""
    engine = IdempotencyEngine(db_session)
    call_count = 0
    art_id = uuid.uuid4()

    art = ArtifactModel(
        id=art_id,
        artifact_type="KNOWLEDGE_STRUCTURE",
        content_hash="c" * 64,
        storage_uri="s3://aegis-artifacts/structure.json",
        mime_type="application/json",
        size_bytes=4096,
        schema_version="1.0.0",
        producer_stage="STRUCTURE",
    )
    db_session.add(art)
    await db_session.commit()

    async def expensive_llm_execution():
        nonlocal call_count
        call_count += 1
        return art_id, {"concepts_extracted": 8, "tokens_used": 1200}

    # First execution by Worker 1
    result1 = await engine.execute_idempotent(
        source_fingerprint="fp_dedup_test",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_dedup_test",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        worker_id="worker-1",
        execute_fn=expensive_llm_execution,
    )

    assert result1.cached is False
    assert result1.result_artifact_id == art_id
    assert call_count == 1

    # Second execution by Worker 2 (concurrent or delayed trigger)
    result2 = await engine.execute_idempotent(
        source_fingerprint="fp_dedup_test",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_dedup_test",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        worker_id="worker-2",
        execute_fn=expensive_llm_execution,
    )

    assert result2.cached is True
    assert result2.result_artifact_id == art_id
    assert result2.result_metadata["concepts_extracted"] == 8
    # Verifying ZERO duplicate executions of the expensive LLM function
    assert call_count == 1


@pytest.mark.asyncio
async def test_database_operation_key_uniqueness(db_session: AsyncSession):
    """Verify that the database schema enforces uniqueness on operation_key."""
    op_key = "op_unique_test_" + uuid.uuid4().hex

    rec1 = IdempotencyRecordModel(
        id=uuid.uuid4(),
        operation_key=op_key,
        stage_name="INDEX",
        stage_version="1.0.0",
        source_fingerprint="fp_uniq",
        config_hash="cfg_uniq",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        status=IdempotencyStatus.COMPLETED,
    )
    db_session.add(rec1)
    await db_session.commit()

    # Attempt inserting duplicate operation_key
    rec2 = IdempotencyRecordModel(
        id=uuid.uuid4(),
        operation_key=op_key,
        stage_name="INDEX",
        stage_version="1.0.0",
        source_fingerprint="fp_uniq",
        config_hash="cfg_uniq",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        status=IdempotencyStatus.ACTIVE,
    )
    db_session.add(rec2)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()
