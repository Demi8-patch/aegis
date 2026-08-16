"""Pydantic schemas for Videos."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import SourceStatus


class VideoBase(BaseModel):
    """Base schema for videos."""

    source_id: uuid.UUID
    external_video_id: str
    url: str
    source_status: SourceStatus = SourceStatus.AVAILABLE
    title: str | None = None
    published_at: datetime | None = None
    duration_seconds: int | None = None
    language: str | None = None
    source_metadata: dict[str, Any] = Field(default_factory=dict)


class VideoCreate(VideoBase):
    """Schema for creating a video."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class VideoUpdate(BaseModel):
    """Schema for updating video metadata and status."""

    title: str | None = None
    source_status: SourceStatus | None = None
    published_at: datetime | None = None
    duration_seconds: int | None = None
    language: str | None = None
    source_metadata: dict[str, Any] | None = None


class VideoRead(VideoBase):
    """Schema for reading a video."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime
