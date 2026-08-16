"""Pydantic schemas for PipelineVersions."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PipelineVersionBase(BaseModel):
    """Base schema for pipeline versions."""

    pipeline_version: str
    schema_version: str
    config_hash: str
    configuration: dict[str, Any] = Field(default_factory=dict)
    ranking_weights: dict[str, float] = Field(
        default_factory=lambda: {
            "semantic": 0.45,
            "lexical": 0.25,
            "confidence": 0.15,
            "evidence_quality": 0.10,
            "version_relevance": 0.05,
        }
    )
    is_active: bool = True


class PipelineVersionCreate(PipelineVersionBase):
    """Schema for creating a pipeline version."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class PipelineVersionRead(PipelineVersionBase):
    """Schema for reading a pipeline version."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
