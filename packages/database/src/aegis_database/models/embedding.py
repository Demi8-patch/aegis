"""SQLAlchemy model for embeddings table."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from aegis_database.base import GUID, Base, TSVectorType, VectorType


class EmbeddingModel(Base):
    """Embedding and full-text search model."""

    __tablename__ = "embeddings"

    id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid.uuid4,
    )
    knowledge_item_id: Mapped[uuid.UUID] = mapped_column(
        GUID,
        ForeignKey("knowledge_items.id", ondelete="CASCADE"),
        nullable=False,
    )
    embedding_model: Mapped[str] = mapped_column(String(100), nullable=False)
    embedding_version: Mapped[str] = mapped_column(String(50), nullable=False)
    embedding = mapped_column(VectorType(1536), nullable=True)
    search_text = mapped_column(TSVectorType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )

    # Relationships
    knowledge_item: Mapped["KnowledgeItemModel"] = relationship(  # noqa: F821
        "KnowledgeItemModel",
        back_populates="embeddings",
    )

    __table_args__ = (
        UniqueConstraint(
            "knowledge_item_id",
            "embedding_model",
            "embedding_version",
            name="uq_embeddings_item_model_version",
        ),
        Index("ix_embeddings_knowledge_item_id", "knowledge_item_id"),
    )
