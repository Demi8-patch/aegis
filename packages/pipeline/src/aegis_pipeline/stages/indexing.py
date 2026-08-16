"""Stage 9: Indexing Stage - Computes vector embeddings and lexical search vectors for knowledge items."""

import json
import logging
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.knowledge import KnowledgeItemModel
from aegis_database.repositories.embedding_repo import EmbeddingRepository
from aegis_database.repositories.knowledge_repo import (
    KnowledgeItemRepository,
    KnowledgePackageRepository,
)
from aegis_domain.enums import ValidationStatus
from aegis_providers.interfaces import EmbeddingProvider

logger = logging.getLogger(__name__)


@dataclass
class IndexingResult:
    """Result of the indexing stage."""

    package_id: uuid.UUID
    indexed_item_count: int
    embedding_model: str
    embedding_version: str


def format_search_text(item: KnowledgeItemModel) -> str:
    """Format searchable text from a knowledge item's title, type, and structured content."""
    parts = [item.title, item.item_type.value]
    if isinstance(item.content, dict):
        for _k, v in item.content.items():
            if isinstance(v, (list, tuple)):
                parts.append(" ".join(str(elem) for elem in v))
            elif isinstance(v, dict):
                parts.append(json.dumps(v))
            elif v is not None:
                parts.append(str(v))
    elif isinstance(item.content, str):
        parts.append(item.content)
    return " ".join(filter(None, parts))


class IndexingStage:
    """Stage 9: Indexes validated knowledge items with vector embeddings and full-text search data."""

    def __init__(
        self,
        session: AsyncSession,
        embedding_provider: EmbeddingProvider,
        pipeline_version: str = "1.0.0",
        schema_version: str = "1.0.0",
    ) -> None:
        self.session = session
        self.embedding_provider = embedding_provider
        self.pipeline_version = pipeline_version
        self.schema_version = schema_version
        self.package_repo = KnowledgePackageRepository(session)
        self.item_repo = KnowledgeItemRepository(session)
        self.embedding_repo = EmbeddingRepository(session)

    async def execute(self, package_id: uuid.UUID) -> IndexingResult:
        """Compute and persist embeddings and search text for all items in a package."""
        package = await self.package_repo.get_by_id(package_id)
        if not package:
            raise ValueError(f"KnowledgePackage {package_id} not found")

        if package.validation_status == ValidationStatus.INVALID:
            logger.warning(f"Skipping indexing for INVALID package {package_id}")
            return IndexingResult(
                package_id=package_id,
                indexed_item_count=0,
                embedding_model=self.embedding_provider.model_name,
                embedding_version=self.pipeline_version,
            )

        items: Sequence[KnowledgeItemModel] = await self.item_repo.list_by_package(package_id)
        if not items:
            logger.info(f"No items to index for package {package_id}")
            return IndexingResult(
                package_id=package_id,
                indexed_item_count=0,
                embedding_model=self.embedding_provider.model_name,
                embedding_version=self.pipeline_version,
            )

        search_texts = [format_search_text(item) for item in items]
        embeddings = await self.embedding_provider.embed_texts(search_texts)

        now = datetime.now(UTC)
        for item, search_text, emb in zip(items, search_texts, embeddings, strict=True):
            # Check if embedding record already exists for this item, model, and version
            existing = await self.embedding_repo.get_by_item_and_model(
                knowledge_item_id=item.id,
                embedding_model=self.embedding_provider.model_name,
                embedding_version=self.pipeline_version,
            )
            if existing:
                existing.embedding = emb
                existing.search_text = search_text
            else:
                emb_model = EmbeddingModel(
                    id=uuid.uuid4(),
                    knowledge_item_id=item.id,
                    embedding_model=self.embedding_provider.model_name,
                    embedding_version=self.pipeline_version,
                    embedding=emb,
                    search_text=search_text,
                    created_at=now,
                )
                self.session.add(emb_model)

        await self.session.commit()

        return IndexingResult(
            package_id=package_id,
            indexed_item_count=len(items),
            embedding_model=self.embedding_provider.model_name,
            embedding_version=self.pipeline_version,
        )
