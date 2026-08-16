"""SQLAlchemy model for artifacts table."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base


class ArtifactModel(Base):
    """Immutable content-addressed artifact model."""

    __tablename__ = "artifacts"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    artifact_type: Mapped[str] = mapped_column(String(50), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_uri: Mapped[str] = mapped_column(Text, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    producer_stage: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationships
    evidence_items: Mapped[list["EvidenceModel"]] = relationship(  # noqa: F821
        "EvidenceModel",
        back_populates="artifact",
    )

    __table_args__ = (
        UniqueConstraint(
            "artifact_type",
            "content_hash",
            "schema_version",
            name="uq_artifacts_type_hash_schema",
        ),
        Index("ix_artifacts_content_hash", "content_hash"),
        Index("ix_artifacts_artifact_type", "artifact_type"),
    )
