"""Pydantic schemas for Evidence."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import EvidenceType


class EvidenceBase(BaseModel):
    """Base schema for extracted evidence."""

    video_id: uuid.UUID
    artifact_id: uuid.UUID
    evidence_type: EvidenceType
    start_seconds: float | None = None
    end_seconds: float | None = None
    content: str | None = None
    confidence: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvidenceCreate(EvidenceBase):
    """Schema for creating evidence."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class EvidenceRead(EvidenceBase):
    """Schema for reading evidence."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
