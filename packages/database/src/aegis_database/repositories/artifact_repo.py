"""Repository for Artifact entities."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.repositories.base import BaseRepository


class ArtifactRepository(BaseRepository[ArtifactModel]):
    """Async repository for immutable artifacts."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(ArtifactModel, session)

    async def get_by_content_hash(
        self,
        artifact_type: str,
        content_hash: str,
        schema_version: str,
    ) -> ArtifactModel | None:
        """Fetch an artifact by content hash and schema version."""
        stmt = select(ArtifactModel).where(
            ArtifactModel.artifact_type == artifact_type,
            ArtifactModel.content_hash == content_hash,
            ArtifactModel.schema_version == schema_version,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_storage_uri(self, storage_uri: str) -> ArtifactModel | None:
        """Fetch an artifact by its storage URI."""
        stmt = select(ArtifactModel).where(ArtifactModel.storage_uri == storage_uri)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_type(
        self, artifact_type: str, limit: int = 100, offset: int = 0
    ) -> Sequence[ArtifactModel]:
        """List artifacts by type."""
        stmt = (
            select(ArtifactModel)
            .where(ArtifactModel.artifact_type == artifact_type)
            .order_by(ArtifactModel.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
