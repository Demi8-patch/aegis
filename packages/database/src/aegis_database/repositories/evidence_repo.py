"""Repository for Evidence entities."""

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.evidence import EvidenceModel
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import EvidenceType


class EvidenceRepository(BaseRepository[EvidenceModel]):
    """Async repository for extracted evidence."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(EvidenceModel, session)

    async def list_by_video_id(
        self, video_id: uuid.UUID, limit: int = 500, offset: int = 0
    ) -> Sequence[EvidenceModel]:
        """List evidence for a video ordered by start timestamp."""
        stmt = (
            select(EvidenceModel)
            .where(EvidenceModel.video_id == video_id)
            .order_by(EvidenceModel.start_seconds.asc().nulls_first())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_artifact_id(self, artifact_id: uuid.UUID) -> Sequence[EvidenceModel]:
        """List evidence derived from an artifact."""
        stmt = select(EvidenceModel).where(EvidenceModel.artifact_id == artifact_id)
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def list_by_type(
        self, video_id: uuid.UUID, evidence_type: EvidenceType
    ) -> Sequence[EvidenceModel]:
        """List evidence for a video filtered by evidence type."""
        stmt = (
            select(EvidenceModel)
            .where(
                EvidenceModel.video_id == video_id,
                EvidenceModel.evidence_type == evidence_type,
            )
            .order_by(EvidenceModel.start_seconds.asc().nulls_first())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
