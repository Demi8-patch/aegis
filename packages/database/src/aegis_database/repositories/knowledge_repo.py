"""Repositories for KnowledgePackage, KnowledgeItem, and KnowledgeRelationship entities."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from aegis_database.models.knowledge import (
    KnowledgeItemModel,
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
)
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import KnowledgeItemType, KnowledgePackageStatus, ValidationStatus


class KnowledgePackageRepository(BaseRepository[KnowledgePackageModel]):
    """Async repository for knowledge packages."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(KnowledgePackageModel, session)

    async def get_by_identity(
        self,
        video_id: uuid.UUID,
        pipeline_version: str,
        schema_version: str,
        source_fingerprint: str,
    ) -> KnowledgePackageModel | None:
        """Fetch package by unique tuple."""
        stmt = select(KnowledgePackageModel).where(
            KnowledgePackageModel.video_id == video_id,
            KnowledgePackageModel.pipeline_version == pipeline_version,
            KnowledgePackageModel.schema_version == schema_version,
            KnowledgePackageModel.source_fingerprint == source_fingerprint,
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_with_items(self, package_id: uuid.UUID) -> KnowledgePackageModel | None:
        """Fetch package with preloaded items and relationships."""
        stmt = (
            select(KnowledgePackageModel)
            .options(
                selectinload(KnowledgePackageModel.items),
                selectinload(KnowledgePackageModel.relationships),
            )
            .where(KnowledgePackageModel.id == package_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_published(
        self, limit: int = 100, offset: int = 0
    ) -> Sequence[KnowledgePackageModel]:
        """List all published packages."""
        stmt = (
            select(KnowledgePackageModel)
            .where(
                KnowledgePackageModel.status == KnowledgePackageStatus.PUBLISHED,
                KnowledgePackageModel.validation_status == ValidationStatus.VALID,
            )
            .order_by(KnowledgePackageModel.published_at.desc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()


class KnowledgeItemRepository(BaseRepository[KnowledgeItemModel]):
    """Async repository for knowledge items."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(KnowledgeItemModel, session)

    async def list_by_package(
        self, package_id: uuid.UUID, limit: int = 200, offset: int = 0
    ) -> Sequence[KnowledgeItemModel]:
        """List items for a knowledge package."""
        stmt = (
            select(KnowledgeItemModel)
            .where(KnowledgeItemModel.package_id == package_id)
            .order_by(KnowledgeItemModel.created_at.asc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_type(
        self, package_id: uuid.UUID, item_type: KnowledgeItemType
    ) -> Sequence[KnowledgeItemModel]:
        """List items in a package filtered by item type."""
        stmt = select(KnowledgeItemModel).where(
            KnowledgeItemModel.package_id == package_id,
            KnowledgeItemModel.item_type == item_type,
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()


class KnowledgeRelationshipRepository(BaseRepository[KnowledgeRelationshipModel]):
    """Async repository for knowledge relationships."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(KnowledgeRelationshipModel, session)

    async def list_by_package(self, package_id: uuid.UUID) -> Sequence[KnowledgeRelationshipModel]:
        """List relationships in a package."""
        stmt = select(KnowledgeRelationshipModel).where(
            KnowledgeRelationshipModel.package_id == package_id
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
