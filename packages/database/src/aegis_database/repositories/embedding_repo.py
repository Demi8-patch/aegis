"""Repository for Embedding entities."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.embedding import EmbeddingModel
from aegis_database.repositories.base import BaseRepository


class EmbeddingRepository(BaseRepository[EmbeddingModel]):
    """Async repository for embeddings and lexical search vectors."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(EmbeddingModel, session)

    async def get_by_item_and_model(
        self,
        knowledge_item_id: uuid.UUID,
        embedding_model: str,
        embedding_version: str,
    ) -> EmbeddingModel | None:
        """Fetch embedding for an item by model and version."""
        stmt = select(EmbeddingModel).where(
            EmbeddingModel.knowledge_item_id == knowledge_item_id,
            EmbeddingModel.embedding_model == embedding_model,
            EmbeddingModel.embedding_version == embedding_version,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_by_item(self, knowledge_item_id: uuid.UUID) -> Sequence[EmbeddingModel]:
        """List embeddings for an item."""
        stmt = select(EmbeddingModel).where(EmbeddingModel.knowledge_item_id == knowledge_item_id)
        result = await self.session.execute(stmt)
        return result.scalars().all()
