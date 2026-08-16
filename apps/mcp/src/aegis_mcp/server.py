"""Aegis Read-Only Model Context Protocol (MCP 2026-07-28) Server."""

import logging
import uuid
from typing import Any

from mcp.server import MCPServer
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import (
    KnowledgeItemModel,
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
)
from aegis_database.models.playlist import PlaylistModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_database.session import create_engine_and_session
from aegis_domain.enums import KnowledgePackageStatus
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.interfaces import EmbeddingProvider
from aegis_retrieval.engine import HybridRetrievalEngine
from aegis_retrieval.interfaces import RetrievalService, SearchQuery

logger = logging.getLogger(__name__)


def create_mcp_server(
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    retrieval_service: RetrievalService | None = None,
) -> MCPServer:
    """Create and configure a read-only Aegis MCP server instance."""
    if session_factory is None:
        _, session_factory = create_engine_and_session()

    if embedding_provider is None:
        embedding_provider = OpenAIEmbeddingProvider()

    if retrieval_service is None:
        retrieval_service = HybridRetrievalEngine(
            session_factory=session_factory,
            embedding_provider=embedding_provider,
        )

    server = MCPServer(
        name="Aegis Knowledge Server",
        instructions="Aegis provides evidence-grounded, versioned instructional knowledge packages via read-only MCP tools.",
    )

    @server.tool()
    async def search_knowledge(
        query: str,
        item_types: list[str] | None = None,
        min_confidence: float = 0.0,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Search published knowledge items and packages using hybrid semantic + lexical retrieval.

        Args:
            query: Natural language query to search knowledge items for.
            item_types: Optional filter for specific item types (e.g. CONCEPT, PROCEDURE, RULE).
            min_confidence: Minimum confidence score filter (0.0 to 1.0).
            limit: Maximum number of ranked results to return (default 10).
        """
        try:
            search_query = SearchQuery(
                text=query,
                limit=limit,
                min_confidence=min_confidence,
                item_types=item_types,
            )
            results = await retrieval_service.search(search_query)

            return {
                "query": query,
                "total": results.total_found,
                "results": [
                    {
                        "knowledge_id": str(r.knowledge_id),
                        "item_type": r.item_type,
                        "title": r.title,
                        "content": r.content,
                        "confidence": r.confidence,
                        "score": r.score,
                        "evidence": [
                            {
                                "evidence_id": str(e.evidence_id),
                                "video_id": str(e.video_id),
                                "start_seconds": e.start_seconds,
                                "end_seconds": e.end_seconds,
                                "snippet": e.snippet,
                            }
                            for e in r.evidence
                        ],
                    }
                    for r in results.results
                ],
            }
        except Exception as ex:
            logger.exception(f"search_knowledge failed: {ex}")
            return {
                "query": query,
                "total": 0,
                "results": [],
                "error": "Failed to execute knowledge search.",
            }

    @server.tool()
    async def get_knowledge(knowledge_id: str) -> dict[str, Any]:
        """Fetch a specific knowledge item by its UUID, including bound evidence citations and relationships.

        Args:
            knowledge_id: UUID string of the knowledge item.
        """
        try:
            item_uuid = uuid.UUID(knowledge_id)
        except ValueError:
            return {"knowledge_id": knowledge_id, "found": False, "error": "Invalid UUID format"}

        async with session_factory() as session:
            stmt = (
                select(KnowledgeItemModel, KnowledgePackageModel)
                .join(
                    KnowledgePackageModel, KnowledgeItemModel.package_id == KnowledgePackageModel.id
                )
                .where(
                    KnowledgeItemModel.id == item_uuid,
                    KnowledgePackageModel.status == KnowledgePackageStatus.PUBLISHED,
                )
            )
            res = await session.execute(stmt)
            row = res.first()
            if not row:
                return {
                    "knowledge_id": knowledge_id,
                    "found": False,
                    "error": "Knowledge item not found or unpublished",
                }

            item, package = row

            # Fetch bound evidence
            evidence_list: list[dict[str, Any]] = []
            if item.evidence_ids:
                ev_uuids = []
                for eid in item.evidence_ids:
                    try:
                        ev_uuids.append(uuid.UUID(eid) if isinstance(eid, str) else eid)
                    except (ValueError, TypeError):
                        pass
                if ev_uuids:
                    stmt_ev = select(EvidenceModel).where(EvidenceModel.id.in_(ev_uuids))
                    ev_res = await session.execute(stmt_ev)
                    for ev in ev_res.scalars().all():
                        evidence_list.append(
                            {
                                "evidence_id": str(ev.id),
                                "video_id": str(ev.video_id),
                                "evidence_type": ev.evidence_type.value
                                if hasattr(ev.evidence_type, "value")
                                else str(ev.evidence_type),
                                "start_seconds": float(ev.start_seconds)
                                if ev.start_seconds is not None
                                else None,
                                "end_seconds": float(ev.end_seconds)
                                if ev.end_seconds is not None
                                else None,
                                "content": ev.content,
                                "confidence": float(ev.confidence)
                                if ev.confidence is not None
                                else None,
                            }
                        )

            # Fetch relationships involving this item
            stmt_rel = select(KnowledgeRelationshipModel).where(
                KnowledgeRelationshipModel.package_id == package.id,
                or_(
                    KnowledgeRelationshipModel.source_item_id == item.id,
                    KnowledgeRelationshipModel.target_item_id == item.id,
                ),
            )
            rel_res = await session.execute(stmt_rel)
            relationships = [
                {
                    "relationship_id": str(rel.id),
                    "source_item_id": str(rel.source_item_id),
                    "target_item_id": str(rel.target_item_id),
                    "relationship_type": rel.relationship_type.value
                    if hasattr(rel.relationship_type, "value")
                    else str(rel.relationship_type),
                    "confidence": float(rel.confidence) if rel.confidence is not None else None,
                    "metadata": rel.metadata_ if isinstance(rel.metadata_, dict) else {},
                }
                for rel in rel_res.scalars().all()
            ]

            return {
                "knowledge_id": str(item.id),
                "found": True,
                "package_id": str(package.id),
                "video_id": str(package.video_id),
                "item_type": item.item_type.value
                if hasattr(item.item_type, "value")
                else str(item.item_type),
                "title": item.title,
                "content": item.content,
                "confidence": float(item.confidence) if item.confidence is not None else None,
                "evidence_support": item.evidence_support.value
                if hasattr(item.evidence_support, "value")
                else str(item.evidence_support),
                "evidence": evidence_list,
                "relationships": relationships,
                "package_version": package.package_version,
                "published_at": package.published_at.isoformat() if package.published_at else None,
            }

    @server.tool()
    async def get_evidence(evidence_id: str) -> dict[str, Any]:
        """Retrieve raw source evidence snippet, timestamps, video association, and confidence.

        Args:
            evidence_id: UUID string of the evidence record.
        """
        try:
            ev_uuid = uuid.UUID(evidence_id)
        except ValueError:
            return {"evidence_id": evidence_id, "found": False, "error": "Invalid UUID format"}

        async with session_factory() as session:
            stmt = (
                select(EvidenceModel, VideoModel)
                .outerjoin(VideoModel, EvidenceModel.video_id == VideoModel.id)
                .where(EvidenceModel.id == ev_uuid)
            )
            res = await session.execute(stmt)
            row = res.first()
            if not row:
                return {
                    "evidence_id": evidence_id,
                    "found": False,
                    "error": "Evidence record not found",
                }

            ev, video = row
            return {
                "evidence_id": str(ev.id),
                "found": True,
                "video_id": str(ev.video_id),
                "video_url": video.url if video else None,
                "video_title": video.title if video else None,
                "evidence_type": ev.evidence_type.value
                if hasattr(ev.evidence_type, "value")
                else str(ev.evidence_type),
                "start_seconds": float(ev.start_seconds) if ev.start_seconds is not None else None,
                "end_seconds": float(ev.end_seconds) if ev.end_seconds is not None else None,
                "content": ev.content,
                "confidence": float(ev.confidence) if ev.confidence is not None else None,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }

    @server.tool()
    async def search_sources(
        query: str,
        limit: int = 10,
    ) -> dict[str, Any]:
        """Search ingested sources, playlists, and videos by title, URL, or metadata.

        Args:
            query: Search term for source title, channel, or URL.
            limit: Maximum number of results to return.
        """
        async with session_factory() as session:
            # Search playlists and videos
            stmt_v = (
                select(VideoModel)
                .where(
                    or_(
                        VideoModel.title.ilike(f"%{query}%"),
                        VideoModel.url.ilike(f"%{query}%"),
                        VideoModel.external_video_id.ilike(f"%{query}%"),
                    )
                )
                .limit(limit)
            )
            v_res = await session.execute(stmt_v)
            videos = v_res.scalars().all()

            stmt_p = (
                select(PlaylistModel)
                .where(
                    or_(
                        PlaylistModel.title.ilike(f"%{query}%"),
                        PlaylistModel.url.ilike(f"%{query}%"),
                    )
                )
                .limit(limit)
            )
            p_res = await session.execute(stmt_p)
            playlists = p_res.scalars().all()

            return {
                "query": query,
                "total": len(videos) + len(playlists),
                "playlists": [
                    {
                        "id": str(p.id),
                        "title": p.title,
                        "url": p.url,
                        "channel_title": p.channel_title,
                        "external_playlist_id": p.external_playlist_id,
                    }
                    for p in playlists
                ],
                "videos": [
                    {
                        "id": str(v.id),
                        "title": v.title,
                        "url": v.url,
                        "external_video_id": v.external_video_id,
                        "duration_seconds": v.duration_seconds,
                        "status": v.source_status.value
                        if hasattr(v.source_status, "value")
                        else str(v.source_status),
                    }
                    for v in videos
                ],
            }

    @server.tool()
    async def get_source(source_id: str) -> dict[str, Any]:
        """Get source/video/playlist details, ingestion status, and published package versions.

        Args:
            source_id: UUID string of the source, playlist, or video.
        """
        try:
            s_uuid = uuid.UUID(source_id)
        except ValueError:
            return {"source_id": source_id, "found": False, "error": "Invalid UUID format"}

        async with session_factory() as session:
            # 1. Check if it's a Video
            v_stmt = select(VideoModel).where(VideoModel.id == s_uuid)
            v_res = await session.execute(v_stmt)
            video = v_res.scalar_one_or_none()

            if video:
                # Fetch published packages for this video
                pkg_stmt = select(KnowledgePackageModel).where(
                    KnowledgePackageModel.video_id == video.id,
                    KnowledgePackageModel.status == KnowledgePackageStatus.PUBLISHED,
                )
                pkg_res = await session.execute(pkg_stmt)
                packages = pkg_res.scalars().all()

                return {
                    "source_id": str(video.id),
                    "type": "video",
                    "found": True,
                    "title": video.title,
                    "url": video.url,
                    "external_video_id": video.external_video_id,
                    "duration_seconds": video.duration_seconds,
                    "status": video.source_status.value
                    if hasattr(video.source_status, "value")
                    else str(video.source_status),
                    "published_packages": [
                        {
                            "package_id": str(pkg.id),
                            "version": pkg.package_version,
                            "published_at": pkg.published_at.isoformat()
                            if pkg.published_at
                            else None,
                            "confidence": float(pkg.confidence) if pkg.confidence else None,
                        }
                        for pkg in packages
                    ],
                }

            # 2. Check if it's a Playlist
            p_stmt = select(PlaylistModel).where(PlaylistModel.id == s_uuid)
            p_res = await session.execute(p_stmt)
            playlist = p_res.scalar_one_or_none()

            if playlist:
                return {
                    "source_id": str(playlist.id),
                    "type": "playlist",
                    "found": True,
                    "title": playlist.title,
                    "url": playlist.url,
                    "channel_title": playlist.channel_title,
                    "external_playlist_id": playlist.external_playlist_id,
                }

            # 3. Check if it's a Source
            s_stmt = select(SourceModel).where(SourceModel.id == s_uuid)
            s_res = await session.execute(s_stmt)
            source = s_res.scalar_one_or_none()

            if source:
                return {
                    "source_id": str(source.id),
                    "type": "source",
                    "found": True,
                    "source_type": source.source_type.value
                    if hasattr(source.source_type, "value")
                    else str(source.source_type),
                    "url": source.url,
                    "external_id": source.external_id,
                }

            return {"source_id": source_id, "found": False, "error": "Source not found"}

    return server


# Default global server instance
mcp = create_mcp_server()


def main():
    """Run the MCP server over stdio or Streamable HTTP."""
    mcp.run()


if __name__ == "__main__":
    main()
