"""SQLAlchemy model for pipeline_versions table."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from aegis_database.base import GUID, Base, JSONType


class PipelineVersionModel(Base):
    """Pipeline and schema version configuration tracking."""

    __tablename__ = "pipeline_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    pipeline_version: Mapped[str] = mapped_column(String(50), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    configuration: Mapped[dict] = mapped_column(
        JSONType,
        nullable=False,
        default=dict,
    )
    ranking_weights: Mapped[dict] = mapped_column(
        JSONType,
        nullable=False,
        default=lambda: {
            "semantic": 0.45,
            "lexical": 0.25,
            "confidence": 0.15,
            "evidence_quality": 0.10,
            "version_relevance": 0.05,
        },
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    __table_args__ = (
        UniqueConstraint(
            "pipeline_version",
            "schema_version",
            "config_hash",
            name="uq_pipeline_versions_identity",
        ),
        Index("ix_pipeline_versions_active", "is_active"),
    )
