"""Repository for ReviewTask entities."""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.review import ReviewTaskModel
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import ReviewTaskStatus


class ReviewTaskRepository(BaseRepository[ReviewTaskModel]):
    """Async repository for review tasks."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(ReviewTaskModel, session)

    async def list_pending(self, limit: int = 100, offset: int = 0) -> Sequence[ReviewTaskModel]:
        """List pending review tasks."""
        stmt = (
            select(ReviewTaskModel)
            .where(ReviewTaskModel.status == ReviewTaskStatus.PENDING)
            .order_by(ReviewTaskModel.created_at.asc())
            .limit(limit)
            .offset(offset)
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def resolve_task(
        self,
        task_id: uuid.UUID,
        status: ReviewTaskStatus,
        reviewer_id: str,
        resolution_notes: str | None = None,
    ) -> ReviewTaskModel | None:
        """Resolve a review task."""
        task = await self.get_by_id(task_id)
        if not task:
            return None

        now = datetime.now(UTC)
        task.status = status
        task.reviewer_id = reviewer_id
        task.resolution_notes = resolution_notes
        task.resolved_at = now
        task.updated_at = now
        await self.session.flush()
        return task
