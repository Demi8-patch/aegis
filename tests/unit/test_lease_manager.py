"""Unit tests for worker lease and heartbeat operations."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_domain.enums import IdempotencyStatus
from aegis_domain.errors import LeaseConflictError
from aegis_pipeline.lease import LeaseManager


@pytest.mark.asyncio
async def test_lease_acquisition_and_conflict(
    session_factory: async_sessionmaker[AsyncSession],
):
    """Verify worker lease acquisition and conflict detection."""
    op_key = "test_op_" + uuid.uuid4().hex

    manager_1 = LeaseManager(session_factory, worker_id="worker-1", default_lease_seconds=300)
    manager_2 = LeaseManager(session_factory, worker_id="worker-2", default_lease_seconds=300)

    # Worker 1 acquires lease
    async with manager_1.hold_lease(
        operation_key=op_key,
        stage_name="ACQUIRE",
        stage_version="1.0.0",
        source_fingerprint="fp123",
        config_hash="cfg123",
        provider="yt-dlp",
        model="none",
        schema_version="1.0.0",
    ) as record:
        assert record.worker_id == "worker-1"
        assert record.status == IdempotencyStatus.ACTIVE

        # Worker 2 attempts concurrent acquisition -> LeaseConflictError
        with pytest.raises(LeaseConflictError):
            async with manager_2.hold_lease(
                operation_key=op_key,
                stage_name="ACQUIRE",
                stage_version="1.0.0",
                source_fingerprint="fp123",
                config_hash="cfg123",
                provider="yt-dlp",
                model="none",
                schema_version="1.0.0",
            ):
                pass
