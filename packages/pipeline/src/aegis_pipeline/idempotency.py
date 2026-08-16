"""Idempotency engine for deterministic, deduplicated stage execution."""

import uuid
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.repositories.idempotency_repo import IdempotencyRepository
from aegis_domain.enums import IdempotencyStatus
from aegis_domain.value_objects import OperationKey


def generate_operation_key(
    source_fingerprint: str,
    stage_name: str,
    stage_version: str,
    config_hash: str,
    provider: str,
    model: str,
    schema_version: str,
) -> str:
    """Deterministic operation key calculation."""
    op_key = OperationKey(
        source_fingerprint=source_fingerprint,
        stage_name=stage_name,
        stage_version=stage_version,
        config_hash=config_hash,
        provider=provider,
        model=model,
        schema_version=schema_version,
    )
    return op_key.value


@dataclass
class IdempotentExecutionResult:
    """Result of an idempotent operation."""

    operation_key: str
    cached: bool
    result_artifact_id: uuid.UUID | None
    result_metadata: dict[str, Any]


class IdempotencyEngine:
    """Orchestrates lease acquisition, execution, and artifact recording."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = IdempotencyRepository(session)

    async def execute_idempotent(
        self,
        source_fingerprint: str,
        stage_name: str,
        stage_version: str,
        config_hash: str,
        provider: str,
        model: str,
        schema_version: str,
        worker_id: str,
        execute_fn: Callable[[], Coroutine[Any, Any, tuple[uuid.UUID | None, dict[str, Any]]]],
        lease_duration_seconds: int = 300,
    ) -> IdempotentExecutionResult:
        """Execute a state-changing operation idempotently.

        If operation has already succeeded, returns cached artifact reference immediately.
        If another worker has active lease, raises LeaseConflictError.
        Otherwise executes, commits result, and marks COMPLETED.
        """
        op_key = generate_operation_key(
            source_fingerprint=source_fingerprint,
            stage_name=stage_name,
            stage_version=stage_version,
            config_hash=config_hash,
            provider=provider,
            model=model,
            schema_version=schema_version,
        )

        existing = await self.repo.get_by_operation_key(op_key)
        if existing and existing.status == IdempotencyStatus.COMPLETED:
            return IdempotentExecutionResult(
                operation_key=op_key,
                cached=True,
                result_artifact_id=existing.result_artifact_id,
                result_metadata=existing.result_metadata,
            )

        # Acquire or reacquire lease
        await self.repo.acquire_lease(
            operation_key=op_key,
            stage_name=stage_name,
            stage_version=stage_version,
            source_fingerprint=source_fingerprint,
            config_hash=config_hash,
            provider=provider,
            model=model,
            schema_version=schema_version,
            worker_id=worker_id,
            lease_duration_seconds=lease_duration_seconds,
        )
        await self.session.commit()

        try:
            artifact_id, metadata = await execute_fn()
            await self.repo.complete_operation(
                operation_key=op_key,
                worker_id=worker_id,
                result_artifact_id=artifact_id,
                result_metadata=metadata,
            )
            await self.session.commit()
            return IdempotentExecutionResult(
                operation_key=op_key,
                cached=False,
                result_artifact_id=artifact_id,
                result_metadata=metadata,
            )
        except Exception as ex:
            await self.session.rollback()
            # Record failure
            try:
                await self.repo.fail_operation(
                    operation_key=op_key,
                    worker_id=worker_id,
                    error_code=type(ex).__name__,
                    error_detail={"error_message": str(ex)},
                    retryable=True,
                )
                await self.session.commit()
            except Exception:
                await self.session.rollback()
            raise
