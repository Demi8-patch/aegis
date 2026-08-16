"""Pydantic schemas for Knowledge Packages, Items, and Relationships."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import (
    EvidenceSupport,
    KnowledgeItemType,
    KnowledgePackageStatus,
    RelationshipType,
    ValidationStatus,
)


# --- Knowledge Item ---
class KnowledgeItemBase(BaseModel):
    """Base schema for structured knowledge items."""

    item_type: KnowledgeItemType
    title: str
    content: dict[str, Any]
    confidence: float | None = None
    validation_status: ValidationStatus = ValidationStatus.VALID
    evidence_ids: list[str] = Field(default_factory=list)
    evidence_support: EvidenceSupport = EvidenceSupport.SUPPORTED


class KnowledgeItemCreate(KnowledgeItemBase):
    """Schema for creating a knowledge item."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    package_id: uuid.UUID


class KnowledgeItemRead(KnowledgeItemBase):
    """Schema for reading a knowledge item."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    package_id: uuid.UUID
    created_at: datetime


# --- Knowledge Relationship ---
class KnowledgeRelationshipBase(BaseModel):
    """Base schema for knowledge item relationships."""

    source_item_id: uuid.UUID
    target_item_id: uuid.UUID
    relationship_type: RelationshipType
    confidence: float | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class KnowledgeRelationshipCreate(KnowledgeRelationshipBase):
    """Schema for creating a knowledge relationship."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    package_id: uuid.UUID


class KnowledgeRelationshipRead(KnowledgeRelationshipBase):
    """Schema for reading a knowledge relationship."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    package_id: uuid.UUID
    created_at: datetime


# --- Knowledge Package ---
class KnowledgePackageBase(BaseModel):
    """Base schema for knowledge packages."""

    video_id: uuid.UUID
    processing_run_id: uuid.UUID
    source_fingerprint: str
    pipeline_version: str
    schema_version: str
    package_version: int = 1
    status: KnowledgePackageStatus = KnowledgePackageStatus.DRAFT
    validation_status: ValidationStatus = ValidationStatus.VALID
    confidence: float | None = None
    summary: dict[str, Any] = Field(default_factory=dict)
    classification: dict[str, Any] = Field(default_factory=dict)


class KnowledgePackageCreate(KnowledgePackageBase):
    """Schema for creating a knowledge package."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class KnowledgePackageUpdate(BaseModel):
    """Schema for updating a knowledge package."""

    status: KnowledgePackageStatus | None = None
    validation_status: ValidationStatus | None = None
    confidence: float | None = None
    published_at: datetime | None = None
    summary: dict[str, Any] | None = None
    classification: dict[str, Any] | None = None


class KnowledgePackageRead(KnowledgePackageBase):
    """Schema for reading a knowledge package with optional items."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    published_at: datetime | None = None
    created_at: datetime
    items: list[KnowledgeItemRead] = Field(default_factory=list)
    relationships: list[KnowledgeRelationshipRead] = Field(default_factory=list)
