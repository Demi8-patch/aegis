"""Retrieval interfaces, query data models, and protocols."""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class EvidenceCitation:
    """Citation linking a retrieved knowledge item to source evidence."""

    evidence_id: uuid.UUID
    video_id: uuid.UUID
    start_seconds: float | None
    end_seconds: float | None
    snippet: str | None


@dataclass
class SearchResultItem:
    """Individual retrieved knowledge item with fusion score and evidence provenance."""

    knowledge_id: uuid.UUID
    item_type: str
    title: str
    content: dict[str, Any]
    confidence: float
    score: float
    evidence: list[EvidenceCitation] = field(default_factory=list)


@dataclass
class SearchResults:
    """Collection of search results matching a query."""

    query: str
    total_found: int
    results: list[SearchResultItem] = field(default_factory=list)


@dataclass
class SearchQuery:
    """Structured query request."""

    text: str
    limit: int = 10
    min_confidence: float = 0.5
    package_ids: Sequence[uuid.UUID] | None = None
    item_types: Sequence[str] | None = None


class RetrievalService(Protocol):
    """Protocol for hybrid semantic + lexical knowledge retrieval."""

    async def search(self, query: SearchQuery) -> SearchResults: ...
