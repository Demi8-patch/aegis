"""Pydantic schemas for Sources."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import SourceType


class SourceBase(BaseModel):
    """Base schema for external sources."""

    source_type: SourceType
    external_id: str
    url: str
    title: str | None = None
    source_metadata: dict[str, Any] = Field(default_factory=dict)


class SourceCreate(SourceBase):
    """Schema for creating a source."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class SourceUpdate(BaseModel):
    """Schema for updating a source."""

    title: str | None = None
    source_metadata: dict[str, Any] | None = None


class SourceRead(SourceBase):
    """Schema for reading a source."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
