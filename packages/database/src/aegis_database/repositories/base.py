"""Generic async base repository pattern for SQLAlchemy 2.0."""

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.base import Base


class BaseRepository[ModelType: Base]:
    """Base generic repository with standard CRUD operations."""

    def __init__(self, model: type[ModelType], session: AsyncSession) -> None:
        self.model = model
        self.session = session

    async def get_by_id(self, entity_id: uuid.UUID) -> ModelType | None:
        """Fetch a single record by primary key UUID."""
        return await self.session.get(self.model, entity_id)

    async def list_all(self, limit: int = 100, offset: int = 0) -> Sequence[ModelType]:
        """List records with pagination."""
        stmt = select(self.model).limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def count(self) -> int:
        """Get total record count."""
        stmt = select(func.count()).select_from(self.model)
        result = await self.session.execute(stmt)
        return result.scalar_one()

    async def create(self, instance: ModelType) -> ModelType:
        """Persist a new model instance."""
        self.session.add(instance)
        await self.session.flush()
        return instance

    async def update(self, instance: ModelType) -> ModelType:
        """Update an existing model instance."""
        await self.session.flush()
        return instance

    async def delete(self, instance: ModelType) -> None:
        """Delete an instance."""
        await self.session.delete(instance)
        await self.session.flush()

    async def delete_by_id(self, entity_id: uuid.UUID) -> bool:
        """Delete a record by UUID."""
        instance = await self.get_by_id(entity_id)
        if instance:
            await self.delete(instance)
            return True
        return False
