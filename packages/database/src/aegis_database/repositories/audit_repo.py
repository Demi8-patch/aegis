"""Repository for AuditEvent entities."""

import uuid
from collections.abc import Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.audit import AuditEventModel
from aegis_database.repositories.base import BaseRepository
from aegis_domain.enums import AuditEventType


class AuditEventRepository(BaseRepository[AuditEventModel]):
    """Async repository for immutable audit events."""

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(AuditEventModel, session)

    async def log_event(
        self,
        event_type: AuditEventType,
        entity_type: str,
        entity_id: uuid.UUID,
        actor: str = "system",
        payload: dict[str, Any] | None = None,
    ) -> AuditEventModel:
        """Create and persist an audit event."""
        event = AuditEventModel(
            id=uuid.uuid4(),
            event_type=event_type,
            entity_type=entity_type,
            entity_id=entity_id,
            actor=actor,
            payload=payload or {},
        )
        return await self.create(event)

    async def list_by_entity(
        self, entity_type: str, entity_id: uuid.UUID
    ) -> Sequence[AuditEventModel]:
        """List audit events for a specific entity."""
        stmt = (
            select(AuditEventModel)
            .where(
                AuditEventModel.entity_type == entity_type,
                AuditEventModel.entity_id == entity_id,
            )
            .order_by(AuditEventModel.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()
