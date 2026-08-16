"""Storage backend protocol and interfaces."""

from typing import Protocol


class StorageBackend(Protocol):
    """Protocol for immutable content-addressed artifact storage backends."""

    async def store(
        self,
        data: bytes,
        content_hash: str | None = None,
        mime_type: str = "application/octet-stream",
    ) -> tuple[str, str, int]:
        """Store bytes immutably.

        Returns:
            tuple[storage_uri, content_hash, size_bytes]
        """
        ...

    async def retrieve(self, storage_uri_or_hash: str) -> bytes:
        """Retrieve stored bytes by URI or content hash."""
        ...

    async def exists(self, storage_uri_or_hash: str) -> bool:
        """Check if an artifact exists in storage."""
        ...

    async def delete(self, storage_uri_or_hash: str) -> bool:
        """Delete an artifact (for administrative/cleanup use only)."""
        ...
