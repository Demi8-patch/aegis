"""Integration tests for IdempotencyEngine execution flow."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_pipeline.idempotency import IdempotencyEngine


@pytest.mark.asyncio
async def test_idempotent_execution_flow(db_session: AsyncSession):
    """Verify that executing the same operation twice reuses cached output."""
    engine = IdempotencyEngine(db_session)
    call_counter = 0

    art_id = uuid.uuid4()
    artifact = ArtifactModel(
        id=art_id,
        artifact_type="EXTRACTION",
        content_hash="d" * 64,
        storage_uri="s3://aegis-artifacts/artifacts/sha256/dd/" + "d" * 64,
        mime_type="application/json",
        size_bytes=4096,
        schema_version="1.0.0",
        producer_stage="STRUCTURE",
    )
    db_session.add(artifact)
    await db_session.commit()

    async def sample_stage_execution():
        nonlocal call_counter
        call_counter += 1
        return art_id, {"concepts_extracted": 5}

    # First execution
    res1 = await engine.execute_idempotent(
        source_fingerprint="fp_test_idem_1",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_test_idem_1",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        worker_id="worker-1",
        execute_fn=sample_stage_execution,
    )
    assert res1.cached is False
    assert res1.result_artifact_id == art_id
    assert call_counter == 1

    # Second execution (identical parameters) -> must return cached result and NOT execute callback
    res2 = await engine.execute_idempotent(
        source_fingerprint="fp_test_idem_1",
        stage_name="STRUCTURE",
        stage_version="1.0.0",
        config_hash="cfg_test_idem_1",
        provider="openai",
        model="gpt-5.6",
        schema_version="1.0.0",
        worker_id="worker-2",
        execute_fn=sample_stage_execution,
    )
    assert res2.cached is True
    assert res2.result_artifact_id == art_id
    assert call_counter == 1  # Callback was not called second time!
