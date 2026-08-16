"""SQLAlchemy models for knowledge_packages, knowledge_items, and knowledge_relationships."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base, JSONType
from aegis_domain.enums import (
    EvidenceSupport,
    KnowledgeItemType,
    KnowledgePackageStatus,
    RelationshipType,
    ValidationStatus,
)


class KnowledgePackageModel(Base):
    """Knowledge package entity model."""

    __tablename__ = "knowledge_packages"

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
    processing_run_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("processing_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    package_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[KnowledgePackageStatus] = mapped_column(
        Enum(KnowledgePackageStatus, name="knowledge_package_status_enum", native_enum=False),
        nullable=False,
        default=KnowledgePackageStatus.DRAFT,
    )
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    pipeline_version: Mapped[str] = mapped_column(String(50), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(50), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 4), nullable=True)
    validation_status: Mapped[ValidationStatus] = mapped_column(
        Enum(ValidationStatus, name="package_validation_status_enum", native_enum=False),
        nullable=False,
        default=ValidationStatus.VALID,
    )
    summary: Mapped[dict] = mapped_column(
        JSONType,
        nullable=False,
        default=dict,
    )
    classification: Mapped[dict] = mapped_column(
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
        back_populates="knowledge_packages",
    )
    processing_run: Mapped["ProcessingRunModel"] = relationship(  # noqa: F821
        "ProcessingRunModel",
        back_populates="knowledge_packages",
    )
    items: Mapped[list["KnowledgeItemModel"]] = relationship(
        "KnowledgeItemModel",
        back_populates="package",
        cascade="all, delete-orphan",
    )
    relationships: Mapped[list["KnowledgeRelationshipModel"]] = relationship(
        "KnowledgeRelationshipModel",
        back_populates="package",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        UniqueConstraint(
            "video_id",
            "pipeline_version",
            "schema_version",
            "source_fingerprint",
            name="uq_knowledge_packages_identity",
        ),
        Index("ix_knowledge_packages_status", "status"),
        Index("ix_knowledge_packages_video_id", "video_id"),
    )


class KnowledgeItemModel(Base):
    """Knowledge item entity model."""

    __tablename__ = "knowledge_items"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    package_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("knowledge_packages.id", ondelete="CASCADE"),
        nullable=False,
    )
    item_type: Mapped[KnowledgeItemType] = mapped_column(
        Enum(KnowledgeItemType, name="knowledge_item_type_enum", native_enum=False),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[dict] = mapped_column(
        JSONType,
        nullable=False,
        default=dict,
    )
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 4), nullable=True)
    validation_status: Mapped[ValidationStatus] = mapped_column(
        Enum(ValidationStatus, name="item_validation_status_enum", native_enum=False),
        nullable=False,
        default=ValidationStatus.VALID,
    )
    evidence_ids: Mapped[list] = mapped_column(
        JSONType,
        nullable=False,
        default=list,
    )
    evidence_support: Mapped[EvidenceSupport] = mapped_column(
        Enum(EvidenceSupport, name="evidence_support_enum", native_enum=False),
        nullable=False,
        default=EvidenceSupport.SUPPORTED,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationships
    package: Mapped["KnowledgePackageModel"] = relationship(
        "KnowledgePackageModel",
        back_populates="items",
    )
    embeddings: Mapped[list["EmbeddingModel"]] = relationship(  # noqa: F821
        "EmbeddingModel",
        back_populates="knowledge_item",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_knowledge_items_package_id", "package_id"),
        Index("ix_knowledge_items_type", "item_type"),
    )


class KnowledgeRelationshipModel(Base):
    """Knowledge relationship linking items."""

    __tablename__ = "knowledge_relationships"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    package_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("knowledge_packages.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_item_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("knowledge_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_item_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("knowledge_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    relationship_type: Mapped[RelationshipType] = mapped_column(
        Enum(RelationshipType, name="relationship_type_enum", native_enum=False),
        nullable=False,
    )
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
    package: Mapped["KnowledgePackageModel"] = relationship(
        "KnowledgePackageModel",
        back_populates="relationships",
    )

    __table_args__ = (
        UniqueConstraint(
            "package_id",
            "source_item_id",
            "target_item_id",
            "relationship_type",
            name="uq_knowledge_relationships_quad",
        ),
        Index("ix_knowledge_relationships_package_id", "package_id"),
        Index("ix_knowledge_relationships_source_item", "source_item_id"),
        Index("ix_knowledge_relationships_target_item", "target_item_id"),
    )
