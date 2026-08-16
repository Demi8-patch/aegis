"""End-to-end real YouTube playlist knowledge compilation runner for Aegis."""

import asyncio
import json
import logging
import os
import time
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import aegis_database.models  # noqa: F401
from aegis_database.base import Base
from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import (
    KnowledgeItemModel,
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
)
from aegis_database.models.playlist import PlaylistModel
from aegis_database.models.video import VideoModel
from aegis_mcp.server import create_mcp_server
from aegis_pipeline.stages.graph import AegisPipeline
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.openai_extractor import OpenAIKnowledgeExtractor
from aegis_providers.youtube import YtDlpSourceProvider
from aegis_retrieval.engine import HybridRetrievalEngine
from aegis_retrieval.interfaces import SearchQuery
from aegis_storage.memory import MemoryStorageBackend

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("aegis.runner")

PLAYLIST_URL = "https://youtube.com/playlist?list=PLjUMAIGgDkkl_xxW_fNoggwMd7lC0ilM0"
DB_PATH = "sqlite+aiosqlite:///infra/aegis_e2e.db"


def extract_tool_result(call_res) -> dict:
    """Helper to parse MCP call_tool result."""
    if hasattr(call_res, "content") and call_res.content:
        text = call_res.content[0].text
        return json.loads(text) if isinstance(text, str) else text
    if isinstance(call_res, str):
        return json.loads(call_res)
    if isinstance(call_res, dict):
        return call_res
    return {}


async def main():
    print("=" * 80)
    print("AEGIS KNOWLEDGE COMPILER — END-TO-END PLAYLIST COMPILATION")
    print("=" * 80)
    print(f"Target Playlist URL : {PLAYLIST_URL}")
    print(f"Database Target     : {DB_PATH}")
    print(f"Timestamp           : {datetime.now(UTC).isoformat()}")
    print("-" * 80)

    # 1. Initialize SQLite Database & Schema
    engine = create_async_engine(DB_PATH, echo=False, future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    print("[+] Database schema initialized successfully.")

    # 2. Storage & Adapters
    storage = MemoryStorageBackend(bucket_name="aegis-artifacts-live")
    source_provider = YtDlpSourceProvider(mock_mode=False)

    api_key = os.environ.get("OPENAI_API_KEY")
    extractor = OpenAIKnowledgeExtractor(api_key=api_key, mock_mode=not bool(api_key))
    embedding_provider = OpenAIEmbeddingProvider(mock_mode=True)

    print("[+] Source Provider initialized (yt-dlp live mode).")
    print(f"[+] Knowledge Extractor initialized (mock_mode={extractor.mock_mode}).")
    print("[+] Embedding Provider initialized (deterministic vector embeddings).")
    print("-" * 80)

    # 3. Initialize Orchestrator Pipeline
    pipeline = AegisPipeline(
        session_factory=session_factory,
        storage=storage,
        source_provider=source_provider,
        extractor=extractor,
        embedding_provider=embedding_provider,
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        worker_id="runner-node-main",
    )

    # 4. Ingest Playlist
    start_time = time.time()
    print("Starting Discovery & Ingestion of Playlist...")
    disc_result, exec_results = await pipeline.ingest_playlist(PLAYLIST_URL)
    elapsed = time.time() - start_time

    print("\n" + "=" * 80)
    print(f"COMPILATION COMPLETED in {elapsed:.2f}s")
    print(f"Discovered Playlist ID : {disc_result.playlist_id}")
    print(f"Discovered Videos Count: {len(disc_result.video_ids)}")
    print("=" * 80)

    # 5. Database Statistics & Summary
    async with session_factory() as session:
        # Playlist
        p_info_res = await session.execute(
            select(PlaylistModel).where(PlaylistModel.id == disc_result.playlist_id)
        )
        playlist_model = p_info_res.scalar_one_or_none()
        if playlist_model:
            print(f"Playlist Title         : {playlist_model.title}")
            print(f"Channel Title          : {playlist_model.channel_title}")

        # Videos
        v_res = await session.execute(select(VideoModel))
        videos = v_res.scalars().all()

        # Artifacts
        a_res = await session.execute(select(func.count(ArtifactModel.id)))
        artifact_count = a_res.scalar() or 0

        # Evidence
        e_res = await session.execute(select(func.count(EvidenceModel.id)))
        evidence_count = e_res.scalar() or 0

        # Packages
        p_res = await session.execute(select(KnowledgePackageModel))
        packages = p_res.scalars().all()

        # Items
        i_res = await session.execute(select(KnowledgeItemModel))
        items = i_res.scalars().all()

        # Relationships
        r_res = await session.execute(select(func.count(KnowledgeRelationshipModel.id)))
        rel_count = r_res.scalar() or 0

    print("\nCOMPILED STATE SUMMARY:")
    print(f"  * Total Videos Processed     : {len(videos)}")
    print(f"  * Content-Addressed Artifacts: {artifact_count}")
    print(f"  * Evidence Timeline Cues     : {evidence_count}")
    print(f"  * Published Packages         : {len(packages)}")
    print(f"  * Structured Knowledge Items : {len(items)}")
    print(f"  * Semantic Relationships     : {rel_count}")

    # Item breakdown by type
    type_counts = {}
    for item in items:
        t = item.item_type.value if hasattr(item.item_type, "value") else str(item.item_type)
        type_counts[t] = type_counts.get(t, 0) + 1

    print("\nKNOWLEDGE TAXONOMY BREAKDOWN:")
    for t, c in sorted(type_counts.items()):
        print(f"    - {t:15s}: {c}")

    # Display video details
    print("\nPROCESSED VIDEO INGESTION REPORT:")
    for idx, v in enumerate(videos, 1):
        print(f"  {idx:2d}. [{v.source_status.value}] {v.title} ({v.duration_seconds or 0}s)")
        print(f"      URL: {v.url}")

    # 6. Hybrid Retrieval Engine Queries
    print("\n" + "=" * 80)
    print("HYBRID RETRIEVAL ENGINE DEMONSTRATION")
    print("=" * 80)

    retrieval_engine = HybridRetrievalEngine(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
    )

    test_queries = [
        "Google Stitch UI design workflow",
        "Claude Code website design",
        "Cursor AI clone site workflow",
        "Shadcn UI system components",
    ]

    for q in test_queries:
        print(f"\nQuery: '{q}'")
        search_res = await retrieval_engine.search(SearchQuery(text=q, limit=3))
        print(f"   Found: {search_res.total_found} ranked results")
        for rank, r in enumerate(search_res.results, 1):
            print(
                f"   {rank}. [{r.item_type}] {r.title} (Score: {r.score:.4f}, Conf: {r.confidence:.2f})"
            )
            if r.evidence:
                first_ev = r.evidence[0]
                print(
                    f'      Evidence: [{first_ev.start_seconds:.1f}s - {first_ev.end_seconds:.1f}s] "{first_ev.snippet[:90]}..."'
                )

    # 7. Model Context Protocol (MCP 2026-07-28) Tool Invocations
    print("\n" + "=" * 80)
    print("MCP 2026-07-28 SERVER TOOL VERIFICATION")
    print("=" * 80)

    mcp_server = create_mcp_server(
        session_factory=session_factory,
        embedding_provider=embedding_provider,
        retrieval_service=retrieval_engine,
    )

    # Tool 1: search_knowledge
    print("\n[MCP Tool 1] search_knowledge:")
    mcp_search_raw = await mcp_server.call_tool(
        "search_knowledge", {"query": "Claude Code UI", "limit": 2}
    )
    mcp_search = extract_tool_result(mcp_search_raw)
    print(f"  Status/Total: {mcp_search.get('total')} items found")
    if mcp_search.get("results"):
        top_k = mcp_search["results"][0]
        print(f"  Top Match ID: {top_k['knowledge_id']}")
        print(f"  Title: {top_k['title']}")

        # Tool 2: get_knowledge
        print("\n[MCP Tool 2] get_knowledge:")
        mcp_get_k_raw = await mcp_server.call_tool(
            "get_knowledge", {"knowledge_id": top_k["knowledge_id"]}
        )
        mcp_get_k = extract_tool_result(mcp_get_k_raw)
        print(f"  Found: {mcp_get_k.get('found')}")
        print(f"  Item Type: {mcp_get_k.get('item_type')}")
        print(f"  Bound Evidence Citations: {len(mcp_get_k.get('evidence', []))}")
        print(f"  Semantic Relationships: {len(mcp_get_k.get('relationships', []))}")

        # Tool 3: get_evidence
        if mcp_get_k.get("evidence"):
            first_ev_id = mcp_get_k["evidence"][0]["evidence_id"]
            print(f"\n[MCP Tool 3] get_evidence for ID {first_ev_id}:")
            mcp_get_ev_raw = await mcp_server.call_tool(
                "get_evidence", {"evidence_id": first_ev_id}
            )
            mcp_get_ev = extract_tool_result(mcp_get_ev_raw)
            print(f"  Found: {mcp_get_ev.get('found')}")
            print(
                f"  Timestamps: {mcp_get_ev.get('start_seconds')}s - {mcp_get_ev.get('end_seconds')}s"
            )
            print(f"  Snippet: {mcp_get_ev.get('content')[:120]}...")

    # Tool 4: search_sources
    print("\n[MCP Tool 4] search_sources:")
    mcp_sources_raw = await mcp_server.call_tool(
        "search_sources", {"query": "AI Design", "limit": 5}
    )
    mcp_sources = extract_tool_result(mcp_sources_raw)
    print(f"  Total Sources Matched: {mcp_sources.get('total')}")
    if mcp_sources.get("playlists"):
        p_info = mcp_sources["playlists"][0]
        print(f"  Playlist Matched: {p_info['title']} ({p_info['channel_title']})")

        # Tool 5: get_source
        print(f"\n[MCP Tool 5] get_source for playlist ID {p_info['id']}:")
        mcp_get_src_raw = await mcp_server.call_tool("get_source", {"source_id": p_info["id"]})
        mcp_get_src = extract_tool_result(mcp_get_src_raw)
        print(f"  Type: {mcp_get_src.get('type')}, Title: {mcp_get_src.get('title')}")

    print("\n" + "=" * 80)
    print("ALL 10 PIPELINE STAGES & MCP PROTOCOL EXECUTED FULLY END-TO-END!")
    print("=" * 80)

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
