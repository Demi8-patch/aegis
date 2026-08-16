"""Integration tests for YouTube acquisition, compiler pipeline, and multi-ingestion idempotency."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.playlist import PlaylistModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_domain.enums import ProcessingRunStatus, ValidationStatus
from aegis_pipeline.stages.graph import AegisPipeline
from aegis_providers.openai_extractor import OpenAIKnowledgeExtractor
from aegis_providers.youtube import YtDlpSourceProvider
from aegis_storage.memory import MemoryStorageBackend


@pytest.mark.asyncio
async def test_full_pipeline_playlist_ingestion(
    session_factory: async_sessionmaker[AsyncSession],
    storage_backend: MemoryStorageBackend,
):
    """End-to-end integration: Discover -> Acquire -> Evidence -> Segment -> Extract -> Bind -> Enhance -> Validate -> Package."""
    # Setup mock yt-dlp provider with deterministic mock playlist
    mock_provider = YtDlpSourceProvider(mock_mode=True)
    mock_extractor = OpenAIKnowledgeExtractor(mock_mode=True)

    pipeline = AegisPipeline(
        session_factory=session_factory,
        storage=storage_backend,
        source_provider=mock_provider,
        extractor=mock_extractor,
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        worker_id="integration-worker-1",
    )

    playlist_url = "https://www.youtube.com/playlist?list=PL_TEST_AEGIS_001"

    # Execute playlist ingestion
    disc_res, exec_results = await pipeline.ingest_playlist(playlist_url)

    assert disc_res.playlist_id is not None
    assert len(disc_res.video_ids) == 3
    assert len(exec_results) == 3

    for res in exec_results:
        assert res.status == ProcessingRunStatus.COMPLETED
        assert res.package_result is not None
        assert res.package_result.validation_status == ValidationStatus.VALID
        assert res.package_result.item_count > 0

    # Verify DB persistence
    async with session_factory() as session:
        # Check source and playlist
        src_res = await session.execute(select(SourceModel))
        assert len(src_res.scalars().all()) >= 1

        pl_res = await session.execute(select(PlaylistModel))
        assert len(pl_res.scalars().all()) == 1

        # Check 3 distinct videos exist
        vid_res = await session.execute(select(VideoModel))
        videos = vid_res.scalars().all()
        assert len(videos) == 3


@pytest.mark.asyncio
async def test_multi_ingestion_idempotency(
    session_factory: async_sessionmaker[AsyncSession],
    storage_backend: MemoryStorageBackend,
):
    """Verify that ingesting the exact same playlist twice results in ZERO duplicate videos and reuses cached state."""
    mock_provider = YtDlpSourceProvider(mock_mode=True)
    mock_extractor = OpenAIKnowledgeExtractor(mock_mode=True)

    pipeline = AegisPipeline(
        session_factory=session_factory,
        storage=storage_backend,
        source_provider=mock_provider,
        extractor=mock_extractor,
        pipeline_version="1.0.0",
        schema_version="1.0.0",
        worker_id="idempotency-worker-1",
    )

    playlist_url = "https://www.youtube.com/playlist?list=PL_IDEMPOTENCY_TEST"

    # --- First Ingestion ---
    disc_res_1, exec_res_1 = await pipeline.ingest_playlist(playlist_url)
    assert len(disc_res_1.video_ids) == 3

    async with session_factory() as session:
        count_1 = await session.scalar(select(func.count(VideoModel.id)))
        assert count_1 == 3

    # --- Second Ingestion (exact same playlist) ---
    disc_res_2, exec_res_2 = await pipeline.ingest_playlist(playlist_url)
    assert len(disc_res_2.video_ids) == 3
    # Same video IDs are returned
    assert set(disc_res_1.video_ids) == set(disc_res_2.video_ids)

    async with session_factory() as session:
        # Video count MUST still be exactly 3 - ZERO duplicates created!
        count_2 = await session.scalar(select(func.count(VideoModel.id)))
        assert count_2 == 3, f"Expected 3 videos after duplicate ingestion, found {count_2}"

        # Playlist count MUST still be exactly 1
        pl_count = await session.scalar(select(func.count(PlaylistModel.id)))
        assert pl_count == 1
