"""Pydantic schemas for ProcessingRuns."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import ProcessingRunStatus


class ProcessingRunBase(BaseModel):
    """Base schema for processing runs."""

    video_id: uuid.UUID
    source_fingerprint: str
    pipeline_version: str
    schema_version: str
    status: ProcessingRunStatus = ProcessingRunStatus.PENDING


class ProcessingRunCreate(ProcessingRunBase):
    """Schema for creating a processing run."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class ProcessingRunUpdate(BaseModel):
    """Schema for updating processing run status and errors."""

    status: ProcessingRunStatus | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_code: str | None = None
    error_detail: dict[str, Any] | None = None


class ProcessingRunRead(ProcessingRunBase):
    """Schema for reading a processing run."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_code: str | None = None
    error_detail: dict[str, Any] | None = None
    created_at: datetime
