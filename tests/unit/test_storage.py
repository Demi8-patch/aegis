"""Unit tests for content-addressed storage adapter."""

import pytest

from aegis_storage.content_addressed import (
    compute_sha256,
    extract_hash_from_path_or_uri,
    get_artifact_storage_path,
)
from aegis_storage.memory import MemoryStorageBackend


def test_content_addressed_path_generation():
    """Verify standard storage path formatting."""
    content = b"Knowledge item content payload"
    chash = compute_sha256(content)
    path = get_artifact_storage_path(chash)
    assert path.startswith("artifacts/sha256/")
    assert path.endswith(chash)
    assert extract_hash_from_path_or_uri(path) == chash


@pytest.mark.asyncio
async def test_memory_storage_backend(storage_backend: MemoryStorageBackend):
    """Verify storage, retrieval, existence check, and deletion in memory adapter."""
    data = b"Sample JSON transcript artifact"
    expected_hash = compute_sha256(data)

    uri, content_hash, size = await storage_backend.store(data, mime_type="application/json")
    assert content_hash == expected_hash
    assert size == len(data)
    assert uri.startswith("s3://test-aegis-artifacts/artifacts/sha256/")

    # Exists check
    assert await storage_backend.exists(uri)
    assert await storage_backend.exists(content_hash)

    # Retrieve check
    retrieved = await storage_backend.retrieve(uri)
    assert retrieved == data

    # Delete check
    deleted = await storage_backend.delete(uri)
    assert deleted is True
    assert not await storage_backend.exists(uri)
