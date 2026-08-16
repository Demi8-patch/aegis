"""SQLAlchemy models for playlists and playlist_memberships tables."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base, JSONType


class PlaylistModel(Base):
    """Playlist entity model."""

    __tablename__ = "playlists"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    external_playlist_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    channel_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    channel_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    playlist_metadata: Mapped[dict] = mapped_column(
        JSONType,
        nullable=False,
        default=dict,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # Relationships
    source: Mapped["SourceModel"] = relationship(  # noqa: F821
        "SourceModel",
        back_populates="playlists",
    )
    memberships: Mapped[list["PlaylistMembershipModel"]] = relationship(
        "PlaylistMembershipModel",
        back_populates="playlist",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_playlists_external_id", "external_playlist_id"),
        Index("ix_playlists_source_id", "source_id"),
    )


class PlaylistMembershipModel(Base):
    """Playlist membership linking playlists to videos."""

    __tablename__ = "playlist_memberships"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    playlist_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("playlists.id", ondelete="CASCADE"),
        nullable=False,
    )
    video_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("videos.id", ondelete="CASCADE"),
        nullable=False,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationships
    playlist: Mapped["PlaylistModel"] = relationship(
        "PlaylistModel",
        back_populates="memberships",
    )
    video: Mapped["VideoModel"] = relationship(  # noqa: F821
        "VideoModel",
        back_populates="playlist_memberships",
    )

    __table_args__ = (
        UniqueConstraint("playlist_id", "video_id", name="uq_playlist_video_membership"),
        Index("ix_playlist_memberships_playlist_id", "playlist_id"),
        Index("ix_playlist_memberships_video_id", "video_id"),
    )
