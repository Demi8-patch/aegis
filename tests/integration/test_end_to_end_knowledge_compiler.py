"""End-to-End Test: Playlist Ingestion -> Knowledge Compilation -> Index & Publish -> Hybrid Search -> MCP."""

import json
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_domain.enums import (
    KnowledgePackageStatus,
    ProcessingRunStatus,
    SourceType,
    ValidationStatus,
)
from aegis_mcp.server import create_mcp_server
from aegis_pipeline.stages.graph import AegisPipeline
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.interfaces import (
    DiscoveredPlaylistMetadata,
    DiscoveredVideoMetadata,
    SourceProvider,
)
from aegis_providers.openai_extractor import OpenAIKnowledgeExtractor
from aegis_retrieval.engine import HybridRetrievalEngine
from aegis_retrieval.interfaces import SearchQuery
from aegis_storage.memory import MemoryStorageBackend


class E2ESourceProvider(SourceProvider):
    """End-to-end source provider fixture."""

    async def discover_playlist(self, playlist_url: str) -> DiscoveredPlaylistMetadata:
        vid1 = DiscoveredVideoMetadata(
            external_video_id="e2e_video_01",
            url="https://youtube.com/watch?v=e2e_video_01",
            title="Building Durable Knowledge Systems with PostgreSQL",
            duration_seconds=420,
            published_at="2026-07-28T12:00:00Z",
            language="en",
            raw_metadata={"uploader": "Aegis Foundation"},
        )
        return DiscoveredPlaylistMetadata(
            external_playlist_id="PL_E2E_01",
            url=playlist_url,
            title="Aegis Architecture Series",
            description="Complete engineering guide",
            channel_id="UC_AEGIS",
            channel_title="Aegis Engineering",
            videos=[vid1],
            raw_metadata={},
        )

    async def discover_video(self, video_url: str) -> DiscoveredVideoMetadata:
        return DiscoveredVideoMetadata(
            external_video_id="e2e_video_01",
            url=video_url,
            title="Building Durable Knowledge Systems with PostgreSQL",
            duration_seconds=420,
            published_at="2026-07-28T12:00:00Z",
            language="en",
            raw_metadata={"uploader": "Aegis Foundation"},
        )

    async def acquire_captions(self, video_url: str) -> dict[str, Any]:
        return {
            "format": "json3",
            "events": [
                {
                    "tStartMs": 0,
                    "dDurationMs": 15000,
                    "segs": [
                        {
                            "utf8": "PostgreSQL is an advanced open source object-relational database system."
                        }
                    ],
                },
                {
                    "tStartMs": 15000,
                    "dDurationMs": 20000,
                    "segs": [
                        {
                            "utf8": "To implement high dimensional vector search, install the pgvector extension and create an HNSW index."
                        }
                    ],
                },
                {
                    "tStartMs": 35000,
                    "dDurationMs": 25000,
                    "segs": [
                        {
                            "utf8": "Idempotency keys must be computed deterministically using SHA-256 over source and configuration."
                        }
                    ],
                },
            ],
        }


@pytest.mark.asyncio
async def test_end_to_end_knowledge_compilation_and_mcp_retrieval(
    session_factory: async_sessionmaker[AsyncSession],
    storage_backend: MemoryStorageBackend,
):
    """Execute complete vertical slice: Ingest -> Extract -> Validate -> Index -> Publish -> Hybrid Search -> MCP."""
    source_provider = E2ESourceProvider()
    extractor = OpenAIKnowledgeExtractor(mock_mode=True)
    embedding_provider = OpenAIEmbeddingProvider(mock_mode=True)

    # 1. Instantiate end-to-end Pipeline
    pipeline = AegisPipeline(
        session_factory=session_factory,
        storage=storage_backend,
        source_provider=source_provider,
        extractor=extractor,
        embedding_provider=embedding_provider,
        pipeline_version="1.0.0",
        schema_version="1.0.0",
    )

    # 2. Ingest Playlist
    disc_result, exec_results = await pipeline.ingest_playlist(
        playlist_url="https://youtube.com/playlist?list=PL_E2E_01",
        source_type=SourceType.YOUTUBE,
    )

    assert len(disc_result.video_ids) == 1
    assert len(exec_results) == 1

    exec_res = exec_results[0]
    assert exec_res.status == ProcessingRunStatus.COMPLETED
    assert exec_res.package_result is not None
    assert exec_res.package_result.validation_status == ValidationStatus.VALID
    assert exec_res.package_result.item_count > 0

    # Verify indexing and publication results
    assert exec_res.indexing_result is not None
    assert exec_res.indexing_result.indexed_item_count == exec_res.package_result.item_count
    assert exec_res.publication_result is not None
    assert exec_res.publication_result.is_published is True
    assert exec_res.publication_result.status == KnowledgePackageStatus.PUBLISHED
    assert exec_res.publication_result.published_at is not None

    # 3. Hybrid Retrieval
    retrieval_engine = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
    )

    search_query = SearchQuery(
        text="PostgreSQL vector search and pgvector HNSW index",
        limit=5,
        min_confidence=0.5,
    )
    search_results = await retrieval_engine.search(search_query)

    assert search_results.total_found >= 1
    assert len(search_results.results) >= 1

    top_item = search_results.results[0]
    assert top_item.confidence >= 0.5
    assert top_item.score > 0.0
    assert len(top_item.evidence) >= 1
    assert top_item.evidence[0].start_seconds is not None

    # 4. Agent MCP Interaction (Read-Only)
    mcp_server = create_mcp_server(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
        retrieval_service=retrieval_engine,
    )

    def extract_tool_result(call_res) -> dict:
        if hasattr(call_res, "content") and call_res.content:
            text = call_res.content[0].text
            return json.loads(text) if isinstance(text, str) else text
        if isinstance(call_res, str):
            return json.loads(call_res)
        return call_res

    # Call MCP search_knowledge
    mcp_search = await mcp_server.call_tool(
        "search_knowledge",
        {"query": "PostgreSQL pgvector", "limit": 5},
    )
    search_json = extract_tool_result(mcp_search)
    assert search_json["total"] >= 1
    assert len(search_json["results"]) >= 1

    # Call MCP get_knowledge
    knowledge_id = search_json["results"][0]["knowledge_id"]
    mcp_get_k = await mcp_server.call_tool("get_knowledge", {"knowledge_id": knowledge_id})
    get_k_json = extract_tool_result(mcp_get_k)
    assert get_k_json["found"] is True
    assert get_k_json["knowledge_id"] == knowledge_id
    assert len(get_k_json["evidence"]) >= 1

    # Call MCP get_evidence
    evidence_id = get_k_json["evidence"][0]["evidence_id"]
    mcp_get_ev = await mcp_server.call_tool("get_evidence", {"evidence_id": evidence_id})
    get_ev_json = extract_tool_result(mcp_get_ev)
    assert get_ev_json["found"] is True
    assert get_ev_json["evidence_id"] == evidence_id
    assert get_ev_json["start_seconds"] is not None
    assert get_ev_json["content"] is not None

    # Call MCP search_sources
    mcp_sources = await mcp_server.call_tool("search_sources", {"query": "PostgreSQL", "limit": 5})
    src_json = extract_tool_result(mcp_sources)
    assert src_json["total"] >= 1
    assert len(src_json["videos"]) >= 1
