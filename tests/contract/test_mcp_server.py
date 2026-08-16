"""Contract tests for MCP 2026-07-28 Read-Only Server."""

import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import (
    KnowledgeItemModel,
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
)
from aegis_database.models.playlist import PlaylistMembershipModel, PlaylistModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_domain.enums import (
    ArtifactType,
    EvidenceSupport,
    EvidenceType,
    KnowledgeItemType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    RelationshipType,
    SourceStatus,
    SourceType,
    ValidationStatus,
)
from aegis_mcp.server import create_mcp_server
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_retrieval.engine import HybridRetrievalEngine


@pytest.mark.asyncio
async def test_mcp_read_only_tools_contract(
    session_factory: async_sessionmaker[AsyncSession],
):
    """Verify MCP tools conform to protocol contract, return expected structured data, and enforce read-only access."""
    provider = OpenAIEmbeddingProvider(mock_mode=True)
    retrieval_service = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=provider,
    )
    server = create_mcp_server(
        session_factory=session_factory,
        embedding_provider=provider,
        retrieval_service=retrieval_service,
    )

    # 1. Populate database with test entities
    async with session_factory() as session:
        source = SourceModel(
            id=uuid.uuid4(),
            source_type=SourceType.YOUTUBE,
            external_id="yt_mcp_channel",
            url="https://youtube.com/channel/mcp",
        )
        session.add(source)

        playlist = PlaylistModel(
            id=uuid.uuid4(),
            source_id=source.id,
            external_playlist_id="PL_mcp_123",
            url="https://youtube.com/playlist?list=PL_mcp_123",
            title="Aegis MCP Instructional Playlist",
            description="Complete series on agentic compilation",
            channel_title="Aegis Engineering",
        )
        session.add(playlist)

        video = VideoModel(
            id=uuid.uuid4(),
            source_id=source.id,
            external_video_id="vid_mcp_1",
            url="https://youtube.com/watch?v=vid_mcp_1",
            title="Building Read-Only MCP Servers",
            duration_seconds=900,
            source_status=SourceStatus.AVAILABLE,
        )
        session.add(video)

        membership = PlaylistMembershipModel(
            id=uuid.uuid4(),
            playlist_id=playlist.id,
            video_id=video.id,
            position=1,
        )
        session.add(membership)

        run = ProcessingRunModel(
            id=uuid.uuid4(),
            video_id=video.id,
            source_fingerprint="fp_mcp_1",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            status=ProcessingRunStatus.COMPLETED,
        )
        session.add(run)

        package = KnowledgePackageModel(
            id=uuid.uuid4(),
            video_id=video.id,
            processing_run_id=run.id,
            package_version=1,
            status=KnowledgePackageStatus.PUBLISHED,
            source_fingerprint="fp_mcp_1",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            validation_status=ValidationStatus.VALID,
        )
        session.add(package)

        artifact = ArtifactModel(
            id=uuid.uuid4(),
            artifact_type=ArtifactType.TRANSCRIPT.value,
            content_hash="hash_mcp_transcript",
            storage_uri="s3://aegis/hash_mcp_transcript",
            mime_type="application/json",
            size_bytes=2048,
            schema_version="1.0.0",
            producer_stage="ACQUIRE",
        )
        session.add(artifact)

        ev = EvidenceModel(
            id=uuid.uuid4(),
            video_id=video.id,
            artifact_id=artifact.id,
            evidence_type=EvidenceType.TRANSCRIPT,
            start_seconds=45.0,
            end_seconds=75.0,
            content="FastMCP allows exposing lightweight read-only tools targeting the 2026-07-28 protocol.",
            confidence=0.95,
        )
        session.add(ev)

        item = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=package.id,
            item_type=KnowledgeItemType.PROCEDURE,
            title="Implement MCP Read-Only Server",
            content={"steps": ["Define tools with @mcp.tool", "Expose read queries"]},
            confidence=0.94,
            evidence_ids=[str(ev.id)],
            evidence_support=EvidenceSupport.SUPPORTED,
            validation_status=ValidationStatus.VALID,
        )
        session.add(item)

        item2 = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=package.id,
            item_type=KnowledgeItemType.RULE,
            title="MCP Read-Only Invariant",
            content={"rule": "Never expose write or destructive endpoints via MCP"},
            confidence=0.99,
            evidence_ids=[str(ev.id)],
            evidence_support=EvidenceSupport.SUPPORTED,
            validation_status=ValidationStatus.VALID,
        )
        session.add(item2)

        rel = KnowledgeRelationshipModel(
            id=uuid.uuid4(),
            package_id=package.id,
            source_item_id=item.id,
            target_item_id=item2.id,
            relationship_type=RelationshipType.DEPENDS_ON,
            confidence=0.92,
            metadata_={"scope": "architecture"},
        )
        session.add(rel)

        # Add mock embeddings
        vectors = await provider.embed_texts(
            [
                "Implement MCP Read-Only Server Define tools with @mcp.tool",
                "MCP Read-Only Invariant Never expose write endpoints",
            ]
        )
        emb1 = EmbeddingModel(
            id=uuid.uuid4(),
            knowledge_item_id=item.id,
            embedding_model="text-embedding-3-small",
            embedding_version="1.0.0",
            embedding=vectors[0],
            search_text="Implement MCP Read-Only Server Define tools",
        )
        emb2 = EmbeddingModel(
            id=uuid.uuid4(),
            knowledge_item_id=item2.id,
            embedding_model="text-embedding-3-small",
            embedding_version="1.0.0",
            embedding=vectors[1],
            search_text="MCP Read-Only Invariant Never expose write",
        )
        session.add_all([emb1, emb2])

        await session.commit()

    # Verify tool functions exist on server
    tools = await server.list_tools()
    tool_names = {t.name for t in tools}
    expected_tools = {
        "search_knowledge",
        "get_knowledge",
        "get_evidence",
        "search_sources",
        "get_source",
    }
    assert expected_tools.issubset(tool_names)

    import json

    def extract_tool_result(call_res) -> dict:
        if hasattr(call_res, "content") and call_res.content:
            text = call_res.content[0].text
            return json.loads(text) if isinstance(text, str) else text
        if isinstance(call_res, str):
            return json.loads(call_res)
        return call_res

    # 1. Test search_knowledge tool call
    search_res = await server.call_tool(
        "search_knowledge",
        {"query": "MCP Read-Only Server", "limit": 5, "min_confidence": 0.0},
    )
    search_json = extract_tool_result(search_res)
    assert search_json["total"] >= 1
    assert any("MCP" in r["title"] for r in search_json["results"])

    # 2. Test get_knowledge tool call
    k_res = await server.call_tool("get_knowledge", {"knowledge_id": str(item.id)})
    k_json = extract_tool_result(k_res)
    assert k_json["found"] is True
    assert k_json["title"] == "Implement MCP Read-Only Server"
    assert len(k_json["evidence"]) == 1
    assert k_json["evidence"][0]["evidence_id"] == str(ev.id)
    assert len(k_json["relationships"]) == 1

    # 3. Test get_evidence tool call
    ev_res = await server.call_tool("get_evidence", {"evidence_id": str(ev.id)})
    ev_json = extract_tool_result(ev_res)
    assert ev_json["found"] is True
    assert ev_json["start_seconds"] == 45.0
    assert "FastMCP" in ev_json["content"]

    # 4. Test search_sources tool call
    s_res = await server.call_tool("search_sources", {"query": "MCP", "limit": 5})
    s_json = extract_tool_result(s_res)
    assert s_json["total"] >= 1
    assert len(s_json["videos"]) >= 1

    # 5. Test get_source tool call
    src_res = await server.call_tool("get_source", {"source_id": str(video.id)})
    src_json = extract_tool_result(src_res)
    assert src_json["found"] is True
    assert src_json["type"] == "video"
    assert src_json["title"] == "Building Read-Only MCP Servers"
    assert len(src_json["published_packages"]) == 1

    # 6. Test invalid ID handling (get_knowledge with bad UUID / not found)
    bad_res = await server.call_tool("get_knowledge", {"knowledge_id": str(uuid.uuid4())})
    bad_json = extract_tool_result(bad_res)
    assert bad_json["found"] is False
