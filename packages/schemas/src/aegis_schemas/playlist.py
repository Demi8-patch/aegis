"""Pydantic schemas for Playlists and PlaylistMemberships."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class PlaylistBase(BaseModel):
    """Base schema for playlists."""

    source_id: uuid.UUID
    external_playlist_id: str
    url: str
    title: str | None = None
    description: str | None = None
    channel_id: str | None = None
    channel_title: str | None = None
    playlist_metadata: dict[str, Any] = Field(default_factory=dict)


class PlaylistCreate(PlaylistBase):
    """Schema for creating a playlist."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)


class PlaylistUpdate(BaseModel):
    """Schema for updating a playlist."""

    title: str | None = None
    description: str | None = None
    channel_title: str | None = None
    playlist_metadata: dict[str, Any] | None = None


class PlaylistRead(PlaylistBase):
    """Schema for reading a playlist."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class PlaylistMembershipCreate(BaseModel):
    """Schema for creating a playlist membership."""

    id: uuid.UUID = Field(default_factory=uuid.uuid4)
    playlist_id: uuid.UUID
    video_id: uuid.UUID
    position: int = 0


class PlaylistMembershipRead(BaseModel):
    """Schema for reading a playlist membership."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    playlist_id: uuid.UUID
    video_id: uuid.UUID
    position: int
    created_at: datetime
