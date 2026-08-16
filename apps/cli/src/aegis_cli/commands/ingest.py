"""Aegis Pipeline Ingestion Command."""

import argparse
import asyncio
import logging
import os
import sys
import uuid

from aegis_database.base import Base
from aegis_database.session import create_engine_and_session
from aegis_domain.enums import ProcessingRunStatus
from aegis_pipeline.stages.graph import AegisPipeline
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.openai_extractor import OpenAIKnowledgeExtractor
from aegis_providers.youtube import YtDlpSourceProvider
from aegis_storage.memory import MemoryStorageBackend
from aegis_storage.s3 import S3StorageBackend

logger = logging.getLogger("aegis.ingest")


async def run_ingest(
    url: str,
    db_url: str | None = None,
    storage_type: str | None = None,
    mock_mode: bool = False,
    worker_id: str | None = None,
) -> int:
    """Compile YouTube playlist or video through the full 10-stage Aegis pipeline."""
    print("=" * 80)
    print(" Aegis Knowledge Compiler — Ingest & Compilation Pipeline")
    print("=" * 80)
    print(f" Target URL    : {url}")
    print(f" Mode          : {'Mock Mode (Testing)' if mock_mode else 'Live Extraction'}")

    target_db_url = db_url or os.getenv("DATABASE_URL")
    engine, session_factory = create_engine_and_session(target_db_url)

    # Initialize tables if SQLite in-memory or fresh DB
    if target_db_url and target_db_url.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    # Select storage backend
    chosen_storage = (storage_type or os.getenv("STORAGE_BACKEND", "s3")).lower()
    if chosen_storage == "memory" or mock_mode:
        storage = MemoryStorageBackend(bucket_name="aegis-artifacts")
        print(" Storage       : In-Memory Storage")
    else:
        try:
            storage = S3StorageBackend()
            print(f" Storage       : S3/MinIO ({os.getenv('S3_BUCKET_NAME', 'aegis-artifacts')})")
        except Exception as ex:
            print(f" [!] S3 unavailable ({ex}), falling back to MemoryStorageBackend")
            storage = MemoryStorageBackend()

    source_provider = YtDlpSourceProvider(mock_mode=mock_mode)
    extractor = OpenAIKnowledgeExtractor(mock_mode=mock_mode)
    embedding_provider = OpenAIEmbeddingProvider(mock_mode=mock_mode)

    pipeline = AegisPipeline(
        session_factory=session_factory,
        storage=storage,
        source_provider=source_provider,
        extractor=extractor,
        embedding_provider=embedding_provider,
        worker_id=worker_id or os.getenv("WORKER_ID", f"cli-{uuid.uuid4().hex[:6]}"),
    )

    print("-" * 80)
    print(" [1/3] Discovering source metadata...")

    if "list=" in url:
        result = await pipeline.process_playlist(url)
        print(f"\n [✓] Playlist Compilation Complete: Playlist ID {result.playlist_id}")
        print(f"     Videos Processed : {len(result.video_runs)}")
        failed_runs = [vr for vr in result.video_runs if vr.status == ProcessingRunStatus.FAILED]
        if failed_runs:
            print(f"     [!] Failed Videos : {len(failed_runs)}")
            return 1
    else:
        # Single video ingestion
        discovered = await source_provider.acquire_source_captions(url)
        result = await pipeline.process_video(discovered.external_video_id)
        print(
            f"\n [✓] Video Compilation Complete: Run ID {result.run_id}, Status: {result.status.value}"
        )
        if result.status == ProcessingRunStatus.FAILED:
            return 1

    print("=" * 80)
    return 0


def main(args: argparse.Namespace) -> None:
    """CLI entrypoint for ingest command."""
    code = asyncio.run(
        run_ingest(
            url=args.url,
            db_url=args.db_url,
            storage_type=args.storage,
            mock_mode=args.mock,
            worker_id=args.worker_id,
        )
    )
    sys.exit(code)
