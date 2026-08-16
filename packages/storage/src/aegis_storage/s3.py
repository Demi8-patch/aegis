"""S3 and MinIO asynchronous storage backend."""

import os

import aioboto3

from aegis_storage.base import StorageBackend
from aegis_storage.content_addressed import compute_sha256, get_artifact_storage_path


class S3StorageBackend(StorageBackend):
    """Asynchronous S3 / MinIO content-addressed storage adapter."""

    def __init__(
        self,
        bucket_name: str | None = None,
        endpoint_url: str | None = None,
        aws_access_key_id: str | None = None,
        aws_secret_access_key: str | None = None,
        region_name: str | None = None,
        use_ssl: bool | None = None,
    ) -> None:
        self.bucket_name = bucket_name or os.getenv("S3_BUCKET_NAME", "aegis-artifacts")
        self.endpoint_url = endpoint_url or os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
        self.aws_access_key_id = aws_access_key_id or os.getenv("S3_ACCESS_KEY_ID", "minioadmin")
        self.aws_secret_access_key = aws_secret_access_key or os.getenv(
            "S3_SECRET_ACCESS_KEY", "minioadmin"
        )
        self.region_name = region_name or os.getenv("S3_REGION_NAME", "us-east-1")
        self.use_ssl = (
            use_ssl if use_ssl is not None else (os.getenv("S3_USE_SSL", "false").lower() == "true")
        )
        self.session = aioboto3.Session()

    def _get_client(self):
        """Create async S3 client context."""
        return self.session.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=self.aws_access_key_id,
            aws_secret_access_key=self.aws_secret_access_key,
            region_name=self.region_name,
            use_ssl=self.use_ssl,
        )

    def _resolve_key(self, storage_uri_or_hash: str) -> str:
        """Resolve storage key from URI or hash."""
        if storage_uri_or_hash.startswith("s3://"):
            return storage_uri_or_hash.replace(f"s3://{self.bucket_name}/", "")
        if "/" in storage_uri_or_hash:
            return storage_uri_or_hash
        return get_artifact_storage_path(storage_uri_or_hash)

    async def ensure_bucket_exists(self) -> None:
        """Create bucket if it doesn't exist yet."""
        async with self._get_client() as s3:
            try:
                await s3.head_bucket(Bucket=self.bucket_name)
            except Exception:
                await s3.create_bucket(Bucket=self.bucket_name)

    async def store(
        self,
        data: bytes,
        content_hash: str | None = None,
        mime_type: str = "application/octet-stream",
    ) -> tuple[str, str, int]:
        """Store bytes immutably in S3."""
        calculated_hash = compute_sha256(data)
        if content_hash and content_hash.lower() != calculated_hash:
            raise ValueError(
                f"Provided hash {content_hash} does not match computed hash {calculated_hash}"
            )

        key = get_artifact_storage_path(calculated_hash)
        async with self._get_client() as s3:
            await s3.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=data,
                ContentType=mime_type,
            )

        uri = f"s3://{self.bucket_name}/{key}"
        return uri, calculated_hash, len(data)

    async def retrieve(self, storage_uri_or_hash: str) -> bytes:
        """Retrieve stored bytes from S3."""
        key = self._resolve_key(storage_uri_or_hash)
        async with self._get_client() as s3:
            response = await s3.get_object(Bucket=self.bucket_name, Key=key)
            async with response["Body"] as stream:
                return await stream.read()

    async def exists(self, storage_uri_or_hash: str) -> bool:
        """Check if an artifact exists in S3."""
        try:
            key = self._resolve_key(storage_uri_or_hash)
            async with self._get_client() as s3:
                await s3.head_object(Bucket=self.bucket_name, Key=key)
                return True
        except Exception:
            return False

    async def delete(self, storage_uri_or_hash: str) -> bool:
        """Delete an artifact from S3."""
        key = self._resolve_key(storage_uri_or_hash)
        async with self._get_client() as s3:
            await s3.delete_object(Bucket=self.bucket_name, Key=key)
            return True
