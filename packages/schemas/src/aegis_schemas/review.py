"""Pydantic schemas for ReviewTasks."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aegis_domain.enums import ReviewTaskStatus


class ReviewTaskBase(BaseModel):
    """Base schema for review tasks."""

    entity_type: str
    entity_id: uuid.UUID
    reason: str
    status: ReviewTaskStatus = ReviewTaskStatus.PENDING
    details: dict[str, Any] = Field(default_factory=dict)
    reviewer_id: str | None = None
    resolution_notes: str | None = None


class ReviewTaskCreate(ReviewTaskBase):
    """Schema for creating a review task."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class ReviewTaskResolveRequest(BaseModel):
    """Schema for operator resolving a review task."""

    status: ReviewTaskStatus  # APPROVED or REJECTED
    reviewer_id: str
    resolution_notes: str | None = None


class ReviewTaskRead(ReviewTaskBase):
    """Schema for reading a review task."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    resolved_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
