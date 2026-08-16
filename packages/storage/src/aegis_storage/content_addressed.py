"""Content-addressed hash and path utilities."""

import hashlib
import re


def compute_sha256(data: bytes) -> str:
    """Compute lowercase hex SHA256 of bytes."""
    return hashlib.sha256(data).hexdigest().lower()


def get_artifact_storage_path(content_hash: str) -> str:
    """Derive deterministic storage path from content hash.

    Format: artifacts/sha256/{hash[:2]}/{hash}
    """
    clean_hash = content_hash.lower().strip()
    if not re.fullmatch(r"[0-9a-f]{64}", clean_hash):
        raise ValueError(f"Invalid 64-character SHA256 hex hash: {content_hash}")
    prefix = clean_hash[:2]
    return f"artifacts/sha256/{prefix}/{clean_hash}"


def extract_hash_from_path_or_uri(uri_or_hash: str) -> str:
    """Extract 64-character hash from a storage URI, path, or raw hash."""
    match = re.search(r"([0-9a-fA-F]{64})", uri_or_hash)
    if match:
        return match.group(1).lower()
    raise ValueError(f"Could not extract SHA256 hash from: {uri_or_hash}")
