"""Provider interfaces and protocols."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class DiscoveredVideoMetadata:
    """Metadata of a video discovered from an external source."""

    external_video_id: str
    url: str
    title: str | None
    duration_seconds: int | None
    published_at: str | None
    language: str | None
    raw_metadata: dict[str, Any]


@dataclass
class DiscoveredPlaylistMetadata:
    """Metadata of a playlist discovered from an external source."""

    external_playlist_id: str
    url: str
    title: str | None
    description: str | None
    channel_id: str | None
    channel_title: str | None
    videos: Sequence[DiscoveredVideoMetadata]
    raw_metadata: dict[str, Any]


class SourceProvider(Protocol):
    """Protocol for discovering playlists and videos from external sources (e.g. YouTube)."""

    async def discover_playlist(self, playlist_url: str) -> DiscoveredPlaylistMetadata: ...

    async def discover_video(self, video_url: str) -> DiscoveredVideoMetadata: ...

    async def acquire_captions(self, video_url: str) -> dict[str, Any]: ...


class TranscriptionProvider(Protocol):
    """Protocol for transcription services (e.g. Whisper, Deepgram)."""

    async def transcribe(
        self, audio_bytes: bytes, language: str | None = None
    ) -> dict[str, Any]: ...


class VisionProvider(Protocol):
    """Protocol for visual frame analysis and OCR."""

    async def analyze_frame(self, frame_bytes: bytes) -> dict[str, Any]: ...


class KnowledgeExtractor(Protocol):
    """Protocol for LLM-based structured knowledge extraction (e.g. OpenAI Responses)."""

    async def extract_knowledge(
        self,
        evidence_content: str,
        segment_metadata: dict[str, Any],
        system_policy: str,
    ) -> dict[str, Any]: ...


class EmbeddingProvider(Protocol):
    """Protocol for vector embeddings (e.g. text-embedding-3-small)."""

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]: ...

    @property
    def dimension(self) -> int: ...

    @property
    def model_name(self) -> str: ...
