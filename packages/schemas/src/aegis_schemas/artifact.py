"""Pydantic schemas for Artifacts."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ArtifactBase(BaseModel):
    """Base schema for immutable artifacts."""

    artifact_type: str
    content_hash: str
    storage_uri: str
    mime_type: str
    size_bytes: int
    schema_version: str
    producer_stage: str


class ArtifactCreate(ArtifactBase):
    """Schema for creating an artifact."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class ArtifactRead(ArtifactBase):
    """Schema for reading an artifact."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
