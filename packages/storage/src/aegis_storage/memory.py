"""In-memory storage backend for fast testing and local execution."""

from aegis_storage.base import StorageBackend
from aegis_storage.content_addressed import compute_sha256, get_artifact_storage_path


class MemoryStorageBackend(StorageBackend):
    """Thread-safe in-memory content-addressed storage backend."""

    def __init__(self, bucket_name: str = "aegis-artifacts") -> None:
        self.bucket_name = bucket_name
        self._storage: dict[str, tuple[bytes, str]] = {}  # key -> (data, mime_type)

    async def store(
        self,
        data: bytes,
        content_hash: str | None = None,
        mime_type: str = "application/octet-stream",
    ) -> tuple[str, str, int]:
        """Store bytes in memory with content addressing."""
        calculated_hash = compute_sha256(data)
        if content_hash and content_hash.lower() != calculated_hash:
            raise ValueError(
                f"Provided hash {content_hash} does not match computed hash {calculated_hash}"
            )

        key = get_artifact_storage_path(calculated_hash)
        self._storage[key] = (data, mime_type)
        uri = f"s3://{self.bucket_name}/{key}"
        return uri, calculated_hash, len(data)

    async def retrieve(self, storage_uri_or_hash: str) -> bytes:
        """Retrieve stored bytes from memory."""
        if storage_uri_or_hash.startswith("s3://"):
            key = storage_uri_or_hash.replace(f"s3://{self.bucket_name}/", "")
        elif "/" in storage_uri_or_hash:
            key = storage_uri_or_hash
        else:
            key = get_artifact_storage_path(storage_uri_or_hash)

        if key not in self._storage:
            raise FileNotFoundError(f"Artifact not found in memory store: {storage_uri_or_hash}")
        return self._storage[key][0]

    async def exists(self, storage_uri_or_hash: str) -> bool:
        """Check if key exists in memory."""
        if storage_uri_or_hash.startswith("s3://"):
            key = storage_uri_or_hash.replace(f"s3://{self.bucket_name}/", "")
        elif "/" in storage_uri_or_hash:
            key = storage_uri_or_hash
        else:
            try:
                key = get_artifact_storage_path(storage_uri_or_hash)
            except ValueError:
                return False
        return key in self._storage

    async def delete(self, storage_uri_or_hash: str) -> bool:
        """Delete from memory."""
        if storage_uri_or_hash.startswith("s3://"):
            key = storage_uri_or_hash.replace(f"s3://{self.bucket_name}/", "")
        elif "/" in storage_uri_or_hash:
            key = storage_uri_or_hash
        else:
            key = get_artifact_storage_path(storage_uri_or_hash)

        if key in self._storage:
            del self._storage[key]
            return True
        return False
