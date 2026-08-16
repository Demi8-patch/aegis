"""Repository for StageRun entities."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.stage import StageRunModel
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import StageRunStatus


class StageRunRepository(BaseRepository[StageRunModel]):
    """Async repository for stage runs."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(StageRunModel, session)

    async def get_by_stage_identity(
        self,
        processing_run_id: uuid.UUID,
        stage_name: str,
        stage_version: str,
    ) -> StageRunModel | None:
        """Fetch a stage run by processing run ID and stage name/version."""
        stmt = select(StageRunModel).where(
            StageRunModel.processing_run_id == processing_run_id,
            StageRunModel.stage_name == stage_name,
            StageRunModel.stage_version == stage_version,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_processing_run(self, processing_run_id: uuid.UUID) -> Sequence[StageRunModel]:
        """List all stage runs for a processing run."""
        stmt = (
            select(StageRunModel)
            .where(StageRunModel.processing_run_id == processing_run_id)
            .order_by(StageRunModel.started_at.asc().nulls_first())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_expired_leases(
        self, current_time: datetime | None = None
    ) -> Sequence[StageRunModel]:
        """Find RUNNING stage runs with expired worker leases."""
        now = current_time or datetime.now(UTC)
        stmt = select(StageRunModel).where(
            and_(
                StageRunModel.status == StageRunStatus.RUNNING,
                StageRunModel.lease_expires_at.is_not(None),
                StageRunModel.lease_expires_at < now,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
