"""Pydantic schemas for Idempotency Records and Leases."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import IdempotencyStatus


class IdempotencyRecordBase(BaseModel):
    """Base schema for idempotency records."""

    operation_key: str
    stage_name: str
    stage_version: str
    source_fingerprint: str
    config_hash: str
    provider: str
    model: str
    schema_version: str
    status: IdempotencyStatus = IdempotencyStatus.ACTIVE
    worker_id: str | None = None
    attempt_count: int = 1
    result_artifact_id: uuid.UUID | None = None
    result_metadata: dict[str, Any] = Field(default_factory=dict)


class IdempotencyRecordCreate(IdempotencyRecordBase):
    """Schema for creating an idempotency record."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    lease_expires_at: datetime | None = None
    heartbeat_at: datetime | None = None


class LeaseAcquireRequest(BaseModel):
    """Schema for requesting a worker lease."""

    operation_key: str
    stage_name: str
    stage_version: str
    source_fingerprint: str
    config_hash: str
    provider: str
    model: str
    schema_version: str
    worker_id: str
    lease_duration_seconds: int = 300


class LeaseHeartbeatRequest(BaseModel):
    """Schema for worker lease heartbeat extension."""

    operation_key: str
    worker_id: str
    extension_seconds: int = 300


class IdempotencyRecordRead(IdempotencyRecordBase):
    """Schema for reading an idempotency record."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    lease_expires_at: datetime | None = None
    heartbeat_at: datetime | None = None
    error_code: str | None = None
    error_detail: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
