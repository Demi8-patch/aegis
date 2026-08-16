"""Domain value objects for Aegis.

Immutable data structures encapsulating core domain identifiers and measures.
Pure Python standard library only.
"""

import hashlib
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ContentHash:
    """Content-addressed SHA256 hash."""

    value: str

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[0-9a-fA-F]{64}", self.value):
            raise ValueError(f"Invalid SHA256 hex string: {self.value}")

    @classmethod
    def from_bytes(cls, data: bytes) -> "ContentHash":
        """Compute SHA256 content hash from raw bytes."""
        return cls(hashlib.sha256(data).hexdigest().lower())

    @classmethod
    def from_string(cls, text: str) -> "ContentHash":
        """Compute SHA256 content hash from text string."""
        return cls(hashlib.sha256(text.encode("utf-8")).hexdigest().lower())

    @property
    def storage_prefix(self) -> str:
        """First 2 characters for content-addressed directory sharding."""
        return self.value[:2].lower()

    @property
    def storage_path(self) -> str:
        """Storage key path: sha256/{prefix}/{hash}."""
        return f"artifacts/sha256/{self.storage_prefix}/{self.value.lower()}"


@dataclass(frozen=True)
class OperationKey:
    """Deterministic operation identity for idempotent processing.

    operation_key = SHA256(source + stage + stage_version + config + provider + model + schema)
    """

    source_fingerprint: str
    stage_name: str
    stage_version: str
    config_hash: str
    provider: str
    model: str
    schema_version: str

    @property
    def value(self) -> str:
        """Calculate deterministic SHA256 hash."""
        raw = (
            f"{self.source_fingerprint}:"
            f"{self.stage_name}:"
            f"{self.stage_version}:"
            f"{self.config_hash}:"
            f"{self.provider}:"
            f"{self.model}:"
            f"{self.schema_version}"
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest().lower()

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class TimeRange:
    """Time range in seconds for media and evidence."""

    start_seconds: float
    end_seconds: float

    def __post_init__(self) -> None:
        if self.start_seconds < 0:
            raise ValueError(f"start_seconds must be >= 0, got {self.start_seconds}")
        if self.end_seconds < self.start_seconds:
            raise ValueError(
                f"end_seconds ({self.end_seconds}) must be >= start_seconds ({self.start_seconds})"
            )

    @property
    def duration(self) -> float:
        return self.end_seconds - self.start_seconds


@dataclass(frozen=True)
class ConfidenceScore:
    """Bounded confidence score between 0.0 and 1.0."""

    value: float

    def __post_init__(self) -> None:
        if not (0.0 <= self.value <= 1.0):
            raise ValueError(f"Confidence score must be between 0.0 and 1.0, got {self.value}")
