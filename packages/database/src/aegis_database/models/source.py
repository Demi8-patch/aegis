"""SQLAlchemy model for sources table."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Enum, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base, JSONType
from aegis_domain.enums import SourceType


class SourceModel(Base):
    """Source entity model."""

    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type_enum", native_enum=False),
        nullable=False,
    )
    external_id: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_metadata: Mapped[dict] = mapped_column(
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
    videos: Mapped[list["VideoModel"]] = relationship(  # noqa: F821
        "VideoModel",
        back_populates="source",
        cascade="all, delete-orphan",
    )
    playlists: Mapped[list["PlaylistModel"]] = relationship(  # noqa: F821
        "PlaylistModel",
        back_populates="source",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint("source_type", "external_id", name="uq_sources_type_external_id"),
        Index("ix_sources_external_id", "external_id"),
    )
