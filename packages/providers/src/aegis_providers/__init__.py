"""Aegis Providers Package."""

from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.error_classifier import SourceErrorClassifier
from aegis_providers.interfaces import (
    DiscoveredPlaylistMetadata,
    DiscoveredVideoMetadata,
    EmbeddingProvider,
    KnowledgeExtractor,
    SourceProvider,
    TranscriptionProvider,
    VisionProvider,
)
from aegis_providers.normalizer import (
    NormalizedTranscriptEntry,
    TranscriptNormalizer,
)
from aegis_providers.openai_extractor import (
    SYSTEM_POLICY_PROMPT,
    OpenAIKnowledgeExtractor,
)
from aegis_providers.youtube import (
    YtDlpSourceProvider,
    extract_youtube_playlist_id,
    extract_youtube_video_id,
)

__all__ = [
    # Interfaces
    "SourceProvider",
    "TranscriptionProvider",
    "VisionProvider",
    "KnowledgeExtractor",
    "EmbeddingProvider",
    "DiscoveredVideoMetadata",
    "DiscoveredPlaylistMetadata",
    # Implementations
    "SourceErrorClassifier",
    "TranscriptNormalizer",
    "NormalizedTranscriptEntry",
    "YtDlpSourceProvider",
    "OpenAIKnowledgeExtractor",
    "OpenAIEmbeddingProvider",
    "SYSTEM_POLICY_PROMPT",
    "extract_youtube_video_id",
    "extract_youtube_playlist_id",
]
