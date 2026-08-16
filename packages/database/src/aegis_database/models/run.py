"""SQLAlchemy model for processing_runs table."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base, JSONType
from aegis_domain.enums import ProcessingRunStatus


class ProcessingRunModel(Base):
    """Processing run entity model."""

    __tablename__ = "processing_runs"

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
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    pipeline_version: Mapped[str] = mapped_column(String(50), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[ProcessingRunStatus] = mapped_column(
        Enum(ProcessingRunStatus, name="processing_run_status_enum", native_enum=False),
        nullable=False,
        default=ProcessingRunStatus.PENDING,
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_detail: Mapped[dict | None] = mapped_column(
        JSONType,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationships
    video: Mapped["VideoModel"] = relationship(  # noqa: F821
        "VideoModel",
        back_populates="processing_runs",
    )
    stage_runs: Mapped[list["StageRunModel"]] = relationship(  # noqa: F821
        "StageRunModel",
        back_populates="processing_run",
        cascade="all, delete-orphan",
    )
    knowledge_packages: Mapped[list["KnowledgePackageModel"]] = relationship(  # noqa: F821
        "KnowledgePackageModel",
        back_populates="processing_run",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint(
            "video_id",
            "source_fingerprint",
            "pipeline_version",
            "schema_version",
            name="uq_processing_runs_identity",
        ),
        Index("ix_processing_runs_video_id", "video_id"),
        Index("ix_processing_runs_status", "status"),
    )
