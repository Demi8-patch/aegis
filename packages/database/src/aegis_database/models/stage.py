"""SQLAlchemy model for stage_runs table."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base, JSONType
from aegis_domain.enums import StageRunStatus


class StageRunModel(Base):
    """Stage run entity model."""

    __tablename__ = "stage_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    processing_run_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("processing_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    stage_name: Mapped[str] = mapped_column(String(50), nullable=False)
    stage_version: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[StageRunStatus] = mapped_column(
        Enum(StageRunStatus, name="stage_run_status_enum", native_enum=False),
        nullable=False,
        default=StageRunStatus.PENDING,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    worker_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    input_artifact_ids: Mapped[list] = mapped_column(
        JSONType,
        nullable=False,
        default=list,
    )
    output_artifact_ids: Mapped[list] = mapped_column(
        JSONType,
        nullable=False,
        default=list,
    )
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_detail: Mapped[dict | None] = mapped_column(
        JSONType,
        nullable=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    processing_run: Mapped["ProcessingRunModel"] = relationship(  # noqa: F821
        "ProcessingRunModel",
        back_populates="stage_runs",
    )

    __table_args__ = (
        UniqueConstraint(
            "processing_run_id",
            "stage_name",
            "stage_version",
            name="uq_stage_runs_stage_identity",
        ),
        Index("ix_stage_runs_processing_run_id", "processing_run_id"),
        Index("ix_stage_runs_status", "status"),
        Index("ix_stage_runs_lease_expires_at", "lease_expires_at"),
    )
