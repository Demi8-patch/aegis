"""Pydantic schemas for StageRuns."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import StageRunStatus


class StageRunBase(BaseModel):
    """Base schema for stage runs."""

    processing_run_id: uuid.UUID
    stage_name: str
    stage_version: str
    status: StageRunStatus = StageRunStatus.PENDING
    attempt_count: int = 0
    worker_id: str | None = None
    input_artifact_ids: list[str] = Field(default_factory=list)
    output_artifact_ids: list[str] = Field(default_factory=list)


class StageRunCreate(StageRunBase):
    """Schema for creating a stage run."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class StageRunUpdate(BaseModel):
    """Schema for updating stage run state, lease, outputs and error info."""

    status: StageRunStatus | None = None
    attempt_count: int | None = None
    worker_id: str | None = None
    lease_expires_at: datetime | None = None
    heartbeat_at: datetime | None = None
    input_artifact_ids: list[str] | None = None
    output_artifact_ids: list[str] | None = None
    error_code: str | None = None
    error_detail: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None


class StageHeartbeatRequest(BaseModel):
    """Schema for extending a worker lease."""

    worker_id: str
    extension_seconds: int = 300


class StageRunRead(StageRunBase):
    """Schema for reading a stage run."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lease_expires_at: datetime | None = None
    heartbeat_at: datetime | None = None
    error_code: str | None = None
    error_detail: dict[str, Any] | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
