"""Repository for IdempotencyRecord entities and worker lease operations."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.idempotency import IdempotencyRecordModel
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import IdempotencyStatus
from aegis_domain.errors import (
    IdempotencyConflictError,
    LeaseConflictError,
    LeaseExpiredError,
)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


class IdempotencyRepository(BaseRepository[IdempotencyRecordModel]):
    """Async repository managing idempotency records and worker leases."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(IdempotencyRecordModel, session)

    async def get_by_operation_key(self, operation_key: str) -> IdempotencyRecordModel | None:
        """Fetch idempotency record by its unique operation key."""
        stmt = select(IdempotencyRecordModel).where(
            IdempotencyRecordModel.operation_key == operation_key
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def acquire_lease(
        self,
        operation_key: str,
        stage_name: str,
        stage_version: str,
        source_fingerprint: str,
        config_hash: str,
        provider: str,
        model: str,
        schema_version: str,
        worker_id: str,
        lease_duration_seconds: int = 300,
    ) -> IdempotencyRecordModel:
        """Atomically acquire or re-acquire a worker lease for an operation.

        Raises:
            IdempotencyConflictError: If operation is already COMPLETED or FAILED_PERMANENT.
            LeaseConflictError: If another worker currently holds an unexpired ACTIVE lease.
        """
        now = datetime.now(UTC)
        expires_at = now + timedelta(seconds=lease_duration_seconds)

        existing = await self.get_by_operation_key(operation_key)

        if existing is None:
            record = IdempotencyRecordModel(
                id=uuid.uuid4(),
                operation_key=operation_key,
                stage_name=stage_name,
                stage_version=stage_version,
                source_fingerprint=source_fingerprint,
                config_hash=config_hash,
                provider=provider,
                model=model,
                schema_version=schema_version,
                status=IdempotencyStatus.ACTIVE,
                worker_id=worker_id,
                lease_expires_at=expires_at,
                heartbeat_at=now,
                attempt_count=1,
            )
            return await self.create(record)

        # Existing record check
        if existing.status == IdempotencyStatus.COMPLETED:
            raise IdempotencyConflictError(operation_key, "COMPLETED")

        if existing.status == IdempotencyStatus.FAILED_PERMANENT:
            raise IdempotencyConflictError(operation_key, "FAILED_PERMANENT")

        # If ACTIVE, verify if lease is still active or expired
        if existing.status == IdempotencyStatus.ACTIVE:
            lease_exp = _ensure_utc(existing.lease_expires_at)
            if lease_exp is not None and lease_exp > now and existing.worker_id != worker_id:
                raise LeaseConflictError(operation_key, existing.worker_id or "unknown")

        # Lease is expired or retryable -> take over lease
        existing.status = IdempotencyStatus.ACTIVE
        existing.worker_id = worker_id
        existing.lease_expires_at = expires_at
        existing.heartbeat_at = now
        existing.attempt_count += 1
        existing.updated_at = now
        await self.session.flush()
        return existing

    async def heartbeat(
        self,
        operation_key: str,
        worker_id: str,
        extension_seconds: int = 300,
    ) -> IdempotencyRecordModel:
        """Extend the lease heartbeat for an active operation.

        Raises:
            LeaseExpiredError: If record not found, or not owned by worker, or already expired.
        """
        now = datetime.now(UTC)
        record = await self.get_by_operation_key(operation_key)

        if (
            record is None
            or record.worker_id != worker_id
            or record.status != IdempotencyStatus.ACTIVE
        ):
            raise LeaseExpiredError(stage_run_id=operation_key, worker_id=worker_id)

        record.heartbeat_at = now
        record.lease_expires_at = now + timedelta(seconds=extension_seconds)
        record.updated_at = now
        await self.session.flush()
        return record

    async def complete_operation(
        self,
        operation_key: str,
        worker_id: str,
        result_artifact_id: uuid.UUID | None = None,
        result_metadata: dict[str, Any] | None = None,
    ) -> IdempotencyRecordModel:
        """Mark an operation as COMPLETED with output artifact reference."""
        now = datetime.now(UTC)
        record = await self.get_by_operation_key(operation_key)

        if record is None:
            raise LeaseExpiredError(stage_run_id=operation_key, worker_id=worker_id)

        record.status = IdempotencyStatus.COMPLETED
        record.result_artifact_id = result_artifact_id
        record.result_metadata = result_metadata or {}
        record.lease_expires_at = None
        record.updated_at = now
        await self.session.flush()
        return record

    async def fail_operation(
        self,
        operation_key: str,
        worker_id: str,
        error_code: str,
        error_detail: dict[str, Any] | None = None,
        retryable: bool = True,
    ) -> IdempotencyRecordModel:
        """Mark an operation as FAILED_RETRYABLE or FAILED_PERMANENT."""
        now = datetime.now(UTC)
        record = await self.get_by_operation_key(operation_key)

        if record is None:
            raise LeaseExpiredError(stage_run_id=operation_key, worker_id=worker_id)

        record.status = (
            IdempotencyStatus.FAILED_RETRYABLE if retryable else IdempotencyStatus.FAILED_PERMANENT
        )
        record.error_code = error_code
        record.error_detail = error_detail or {}
        record.lease_expires_at = None
        record.updated_at = now
        await self.session.flush()
        return record

    async def list_expired_leases(
        self, current_time: datetime | None = None
    ) -> Sequence[IdempotencyRecordModel]:
        """Find ACTIVE records with expired worker leases."""
        now = current_time or datetime.now(UTC)
        stmt = select(IdempotencyRecordModel).where(
            and_(
                IdempotencyRecordModel.status == IdempotencyStatus.ACTIVE,
                IdempotencyRecordModel.lease_expires_at.is_not(None),
                IdempotencyRecordModel.lease_expires_at < now,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
