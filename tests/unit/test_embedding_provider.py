"""Unit tests for OpenAIEmbeddingProvider."""

import math

import pytest

from aegis_providers.embedding import OpenAIEmbeddingProvider


@pytest.mark.asyncio
async def test_embedding_provider_attributes():
    """Verify default model and dimension properties."""
    provider = OpenAIEmbeddingProvider(mock_mode=True)
    assert provider.model_name == "text-embedding-3-small"
    assert provider.dimension == 1536


@pytest.mark.asyncio
async def test_deterministic_mock_embeddings():
    """Verify mock embeddings are deterministic, unit-normalized, and reproducible."""
    provider = OpenAIEmbeddingProvider(mock_mode=True)

    text_1 = "PostgreSQL pgvector extension for high-dimensional vector search"
    text_2 = "PostgreSQL pgvector extension for high-dimensional vector search"
    text_3 = "YouTube transcript acquisition and Whisper normalization"

    vectors = await provider.embed_texts([text_1, text_2, text_3])
    assert len(vectors) == 3
    assert len(vectors[0]) == 1536
    assert len(vectors[1]) == 1536
    assert len(vectors[2]) == 1536

    # Identical inputs must yield identical vectors
    assert vectors[0] == vectors[1]

    # Different inputs must yield different vectors
    assert vectors[0] != vectors[2]

    # All vectors must have unit length (L2 norm = 1.0)
    for vec in vectors:
        norm = math.sqrt(sum(x * x for x in vec))
        assert pytest.approx(norm, rel=1e-4) == 1.0


@pytest.mark.asyncio
async def test_embedding_empty_input():
    """Verify empty text list returns empty list."""
    provider = OpenAIEmbeddingProvider(mock_mode=True)
    vectors = await provider.embed_texts([])
    assert vectors == []
