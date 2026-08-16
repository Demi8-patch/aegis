"""Pydantic schemas for AuditEvents."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import AuditEventType


class AuditEventBase(BaseModel):
    """Base schema for audit events."""

    event_type: AuditEventType
    entity_type: str
    entity_id: uuid.UUID
    actor: str = "system"
    payload: dict[str, Any] = Field(default_factory=dict)


class AuditEventCreate(AuditEventBase):
    """Schema for creating an audit event."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class AuditEventRead(AuditEventBase):
    """Schema for reading an audit event."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
