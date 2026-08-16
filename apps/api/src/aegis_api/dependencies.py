"""FastAPI dependency injection providers."""

import os
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.session import create_engine_and_session
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.interfaces import (
    EmbeddingProvider,
    KnowledgeExtractor,
    SourceProvider,
)
from aegis_providers.openai_extractor import OpenAIKnowledgeExtractor
from aegis_providers.youtube import YtDlpSourceProvider
from aegis_retrieval.engine import HybridRetrievalEngine
from aegis_retrieval.interfaces import RetrievalService
from aegis_storage.base import StorageBackend
from aegis_storage.memory import MemoryStorageBackend
from aegis_storage.s3 import S3StorageBackend

# Global singletons / lazy loaders
_engine = None
_session_factory: async_sessionmaker[AsyncSession] | None = None
_storage: StorageBackend | None = None
_source_provider: SourceProvider | None = None
_extractor: KnowledgeExtractor | None = None
_embedding_provider: EmbeddingProvider | None = None
_retrieval_service: RetrievalService | None = None


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Get or create the global async session factory."""
    global _engine, _session_factory
    if _session_factory is None:
        _engine, _session_factory = create_engine_and_session()
    return _session_factory


def set_session_factory(factory: async_sessionmaker[AsyncSession]) -> None:
    """Override session factory (used for testing)."""
    global _session_factory
    _session_factory = factory


async def get_db_session() -> AsyncGenerator[AsyncSession]:
    """Provide a transactional async database session."""
    factory = get_session_factory()
    async with factory() as session:
        yield session


def get_storage() -> StorageBackend:
    """Get the storage backend singleton."""
    global _storage
    if _storage is None:
        if os.getenv("STORAGE_BACKEND", "").lower() == "memory":
            _storage = MemoryStorageBackend()
        else:
            try:
                _storage = S3StorageBackend()
            except Exception:
                _storage = MemoryStorageBackend()
    return _storage


def set_storage(storage: StorageBackend) -> None:
    """Override storage backend (used for testing)."""
    global _storage
    _storage = storage


def get_source_provider() -> SourceProvider:
    """Get the source provider singleton."""
    global _source_provider
    if _source_provider is None:
        _source_provider = YtDlpSourceProvider()
    return _source_provider


def set_source_provider(provider: SourceProvider) -> None:
    """Override source provider (used for testing)."""
    global _source_provider
    _source_provider = provider


def get_extractor() -> KnowledgeExtractor:
    """Get the knowledge extractor singleton."""
    global _extractor
    if _extractor is None:
        _extractor = OpenAIKnowledgeExtractor()
    return _extractor


def set_extractor(extractor: KnowledgeExtractor) -> None:
    """Override extractor (used for testing)."""
    global _extractor
    _extractor = extractor


def get_embedding_provider() -> EmbeddingProvider:
    """Get the embedding provider singleton."""
    global _embedding_provider
    if _embedding_provider is None:
        _embedding_provider = OpenAIEmbeddingProvider()
    return _embedding_provider


def set_embedding_provider(provider: EmbeddingProvider) -> None:
    """Override embedding provider (used for testing)."""
    global _embedding_provider
    _embedding_provider = provider


def get_retrieval_service(
    session_factory: Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)],
    embedding_provider: Annotated[EmbeddingProvider, Depends(get_embedding_provider)],
) -> RetrievalService:
    """Provide retrieval service instance."""
    global _retrieval_service
    if _retrieval_service is None:
        _retrieval_service = HybridRetrievalEngine(
            session_factory=session_factory,
            embedding_provider=embedding_provider,
        )
    return _retrieval_service


def set_retrieval_service(service: RetrievalService) -> None:
    """Override retrieval service (used for testing)."""
    global _retrieval_service
    _retrieval_service = service
