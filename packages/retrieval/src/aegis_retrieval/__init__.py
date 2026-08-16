"""Aegis Retrieval Package."""

from aegis_retrieval.engine import HybridRetrievalEngine
from aegis_retrieval.interfaces import (
    EvidenceCitation,
    RetrievalService,
    SearchQuery,
    SearchResultItem,
    SearchResults,
)

__all__ = [
    "EvidenceCitation",
    "SearchResultItem",
    "SearchResults",
    "SearchQuery",
    "RetrievalService",
    "HybridRetrievalEngine",
]
