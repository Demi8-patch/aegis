"""Worker lease and heartbeat manager."""

import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.idempotency import IdempotencyRecordModel
from aegis_database.repositories.idempotency_repo import IdempotencyRepository

logger = logging.getLogger(__name__)


class LeaseManager:
    """Manages worker leases and background heartbeats."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        worker_id: str,
        default_lease_seconds: int = 300,
        heartbeat_interval_seconds: int = 15,
    ) -> None:
        self.session_factory = session_factory
        self.worker_id = worker_id
        self.default_lease_seconds = default_lease_seconds
        self.heartbeat_interval_seconds = heartbeat_interval_seconds

    async def heartbeat_once(self, operation_key: str) -> None:
        """Perform a single heartbeat extension."""
        async with self.session_factory() as session:
            repo = IdempotencyRepository(session)
            await repo.heartbeat(
                operation_key=operation_key,
                worker_id=self.worker_id,
                extension_seconds=self.default_lease_seconds,
            )
            await session.commit()

    @asynccontextmanager
    async def hold_lease(
        self,
        operation_key: str,
        stage_name: str,
        stage_version: str,
        source_fingerprint: str,
        config_hash: str,
        provider: str,
        model: str,
        schema_version: str,
    ) -> AsyncGenerator[IdempotencyRecordModel]:
        """Async context manager that acquires a lease and maintains a background heartbeat."""
        async with self.session_factory() as session:
            repo = IdempotencyRepository(session)
            record = await repo.acquire_lease(
                operation_key=operation_key,
                stage_name=stage_name,
                stage_version=stage_version,
                source_fingerprint=source_fingerprint,
                config_hash=config_hash,
                provider=provider,
                model=model,
                schema_version=schema_version,
                worker_id=self.worker_id,
                lease_duration_seconds=self.default_lease_seconds,
            )
            await session.commit()

        stop_event = asyncio.Event()

        async def _heartbeat_loop() -> None:
            while not stop_event.is_set():
                try:
                    await asyncio.sleep(self.heartbeat_interval_seconds)
                    if stop_event.is_set():
                        break
                    await self.heartbeat_once(operation_key)
                except asyncio.CancelledError:
                    break
                except Exception as ex:
                    logger.warning(f"Heartbeat failed for {operation_key}: {ex}")

        heartbeat_task = asyncio.create_task(_heartbeat_loop())

        try:
            yield record
        finally:
            stop_event.set()
            heartbeat_task.cancel()
            try:
                await heartbeat_task
            except asyncio.CancelledError:
                pass
