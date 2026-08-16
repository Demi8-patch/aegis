"""Repository for Source entities."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.source import SourceModel
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import SourceType


class SourceRepository(BaseRepository[SourceModel]):
    """Async repository for sources."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(SourceModel, session)

    async def get_by_external_id(
        self, source_type: SourceType, external_id: str
    ) -> SourceModel | None:
        """Fetch a source by its type and external ID."""
        stmt = select(SourceModel).where(
            SourceModel.source_type == source_type,
            SourceModel.external_id == external_id,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_url(self, url: str) -> SourceModel | None:
        """Fetch a source by URL."""
        stmt = select(SourceModel).where(SourceModel.url == url)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
