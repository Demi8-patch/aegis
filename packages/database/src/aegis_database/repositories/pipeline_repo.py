"""Repository for PipelineVersion entities."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.pipeline_version import PipelineVersionModel
from aegis_database.repositories.base import BaseRepository


class PipelineVersionRepository(BaseRepository[PipelineVersionModel]):
    """Async repository for pipeline configuration versions."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(PipelineVersionModel, session)

    async def get_by_version(
        self,
        pipeline_version: str,
        schema_version: str,
        config_hash: str,
    ) -> PipelineVersionModel | None:
        """Fetch pipeline version by triple."""
        stmt = select(PipelineVersionModel).where(
            PipelineVersionModel.pipeline_version == pipeline_version,
            PipelineVersionModel.schema_version == schema_version,
            PipelineVersionModel.config_hash == config_hash,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active(self) -> Sequence[PipelineVersionModel]:
        """Fetch active pipeline configurations."""
        stmt = select(PipelineVersionModel).where(PipelineVersionModel.is_active.is_(True))
        result = await self.session.execute(stmt)
        return result.scalars().all()
