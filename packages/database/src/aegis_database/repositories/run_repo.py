"""Repository for ProcessingRun entities."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.run import ProcessingRunModel
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import ProcessingRunStatus


class ProcessingRunRepository(BaseRepository[ProcessingRunModel]):
    """Async repository for processing runs."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(ProcessingRunModel, session)

    async def get_by_identity(
        self,
        video_id: uuid.UUID,
        source_fingerprint: str,
        pipeline_version: str,
        schema_version: str,
    ) -> ProcessingRunModel | None:
        """Fetch processing run by deterministic video & version tuple."""
        stmt = select(ProcessingRunModel).where(
            ProcessingRunModel.video_id == video_id,
            ProcessingRunModel.source_fingerprint == source_fingerprint,
            ProcessingRunModel.pipeline_version == pipeline_version,
            ProcessingRunModel.schema_version == schema_version,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_video_id(
        self, video_id: uuid.UUID, limit: int = 100, offset: int = 0
    ) -> Sequence[ProcessingRunModel]:
        """List processing runs for a video."""
        stmt = (
            select(ProcessingRunModel)
            .where(ProcessingRunModel.video_id == video_id)
            .order_by(ProcessingRunModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_status(
        self, status: ProcessingRunStatus, limit: int = 100, offset: int = 0
    ) -> Sequence[ProcessingRunModel]:
        """List processing runs by status."""
        stmt = (
            select(ProcessingRunModel)
            .where(ProcessingRunModel.status == status)
            .order_by(ProcessingRunModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
