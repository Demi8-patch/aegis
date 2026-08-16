"""SQLAlchemy model for idempotency_records table."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from aegis_database.base import GUID, Base, JSONType
from aegis_domain.enums import IdempotencyStatus


class IdempotencyRecordModel(Base):
    """Idempotency record model guaranteeing exactly-once artifact generation."""

    __tablename__ = "idempotency_records"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    operation_key: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
    )
    stage_name: Mapped[str] = mapped_column(String(50), nullable=False)
    stage_version: Mapped[str] = mapped_column(String(50), nullable=False)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    provider: Mapped[str] = mapped_column(String(100), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[IdempotencyStatus] = mapped_column(
        Enum(IdempotencyStatus, name="idempotency_status_enum", native_enum=False),
        nullable=False,
        default=IdempotencyStatus.ACTIVE,
    )
    worker_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    result_artifact_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID,
        ForeignKey("artifacts.id", ondelete="SET NULL"),
        nullable=True,
    )
    result_metadata: Mapped[dict] = mapped_column(
        JSONType,
        nullable=False,
        default=dict,
    )
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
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
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    __table_args__ = (
        Index("ix_idempotency_records_op_key", "operation_key"),
        Index("ix_idempotency_records_status", "status"),
        Index("ix_idempotency_records_lease_expires_at", "lease_expires_at"),
    )
