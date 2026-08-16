"""SQLAlchemy model for evidence table."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base, JSONType
from aegis_domain.enums import EvidenceType


class EvidenceModel(Base):
    """Evidence entity model."""

    __tablename__ = "evidence"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    video_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("videos.id", ondelete="CASCADE"),
        nullable=False,
    )
    artifact_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("artifacts.id", ondelete="CASCADE"),
        nullable=False,
    )
    evidence_type: Mapped[EvidenceType] = mapped_column(
        Enum(EvidenceType, name="evidence_type_enum", native_enum=False),
        nullable=False,
    )
    start_seconds: Mapped[float | None] = mapped_column(Numeric(10, 3), nullable=True)
    end_seconds: Mapped[float | None] = mapped_column(Numeric(10, 3), nullable=True)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 4), nullable=True)
    metadata_: Mapped[dict] = mapped_column(
        "metadata",
        JSONType,
        nullable=False,
        default=dict,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationships
    video: Mapped["VideoModel"] = relationship(  # noqa: F821
        "VideoModel",
        back_populates="evidence",
    )
    artifact: Mapped["ArtifactModel"] = relationship(  # noqa: F821
        "ArtifactModel",
        back_populates="evidence_items",
    )

    __table_args__ = (
        Index("ix_evidence_video_id", "video_id"),
        Index("ix_evidence_artifact_id", "artifact_id"),
        Index("ix_evidence_type", "evidence_type"),
    )
