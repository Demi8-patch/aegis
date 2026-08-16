"""SQLAlchemy model for videos table."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base, JSONType
from aegis_domain.enums import SourceStatus


class VideoModel(Base):
    """Video entity model."""

    __tablename__ = "videos"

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
    external_video_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )
    url: Mapped[str] = mapped_column(Text, nullable=False)
    source_status: Mapped[SourceStatus] = mapped_column(
        Enum(SourceStatus, name="source_status_enum", native_enum=False),
        nullable=False,
        default=SourceStatus.AVAILABLE,
    )
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    language: Mapped[str | None] = mapped_column(String(50), nullable=True)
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
    source: Mapped["SourceModel"] = relationship(  # noqa: F821
        "SourceModel",
        back_populates="videos",
    )
    playlist_memberships: Mapped[list["PlaylistMembershipModel"]] = relationship(  # noqa: F821
        "PlaylistMembershipModel",
        back_populates="video",
        cascade="all, delete-orphan",
    )
    processing_runs: Mapped[list["ProcessingRunModel"]] = relationship(  # noqa: F821
        "ProcessingRunModel",
        back_populates="video",
        cascade="all, delete-orphan",
    )
    evidence: Mapped[list["EvidenceModel"]] = relationship(  # noqa: F821
        "EvidenceModel",
        back_populates="video",
        cascade="all, delete-orphan",
    )
    knowledge_packages: Mapped[list["KnowledgePackageModel"]] = relationship(  # noqa: F821
        "KnowledgePackageModel",
        back_populates="video",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_videos_external_video_id", "external_video_id"),
        Index("ix_videos_source_id", "source_id"),
    )
