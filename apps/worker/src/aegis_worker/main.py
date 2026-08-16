"""Aegis Background Worker and Reconciliation Daemon."""

import asyncio
import logging
import os
import signal
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.run import ProcessingRunModel
from aegis_database.session import create_engine_and_session
from aegis_domain.enums import ProcessingRunStatus
from aegis_pipeline.reconciler import ReconcilerService
from aegis_pipeline.stages.graph import AegisPipeline
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.openai_extractor import OpenAIKnowledgeExtractor
from aegis_providers.youtube import YtDlpSourceProvider
from aegis_storage.base import StorageBackend
from aegis_storage.memory import MemoryStorageBackend
from aegis_storage.s3 import S3StorageBackend

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("aegis_worker")


class WorkerApp:
    """Durable worker daemon polling runs, executing AegisPipeline, and running periodic reconciliation."""

    def __init__(
        self,
        worker_id: str | None = None,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        storage: StorageBackend | None = None,
        poll_interval: float = 5.0,
        reconciliation_interval: float = 30.0,
    ) -> None:
        self.worker_id = worker_id or os.getenv("WORKER_ID", f"worker-{uuid.uuid4().hex[:8]}")
        self.poll_interval = float(os.getenv("POLL_INTERVAL_SECONDS", str(poll_interval)))
        self.reconciliation_interval = float(
            os.getenv("RECONCILIATION_INTERVAL_SECONDS", str(reconciliation_interval))
        )
        self.session_factory = session_factory
        self.storage = storage
        self._running = True

    async def run(self) -> None:
        """Main worker loop coordinating run execution and background reconciliation."""
        logger.info(f"Starting Aegis Worker: {self.worker_id}")

        if self.session_factory is None:
            _, self.session_factory = create_engine_and_session()

        if self.storage is None:
            if os.getenv("STORAGE_BACKEND", "").lower() == "memory":
                self.storage = MemoryStorageBackend()
            else:
                try:
                    self.storage = S3StorageBackend()
                except Exception:
                    self.storage = MemoryStorageBackend()

        source_provider = YtDlpSourceProvider()
        extractor = OpenAIKnowledgeExtractor()
        embedding_provider = OpenAIEmbeddingProvider()

        pipeline = AegisPipeline(
            session_factory=self.session_factory,
            storage=self.storage,
            source_provider=source_provider,
            extractor=extractor,
            embedding_provider=embedding_provider,
            worker_id=self.worker_id,
        )

        last_reconciled_time = 0.0

        while self._running:
            loop_time = asyncio.get_event_loop().time()

            # 1. Periodic Reconciliation
            if loop_time - last_reconciled_time >= self.reconciliation_interval:
                try:
                    async with self.session_factory() as session:
                        reconciler = ReconcilerService(session, storage_backend=self.storage)
                        report = await reconciler.run_full_reconciliation()
                        if (
                            report.recovered_idempotency_leases > 0
                            or report.recovered_stage_runs > 0
                            or report.missing_artifacts_detected > 0
                        ):
                            logger.info(
                                f"Reconciliation report: recovered {report.recovered_stage_runs} stages, "
                                f"{report.recovered_idempotency_leases} idempotency leases, "
                                f"{report.missing_artifacts_detected} missing artifacts."
                            )
                    last_reconciled_time = loop_time
                except Exception as ex:
                    logger.error(f"Error during reconciliation: {ex}")

            # 2. Poll for Pending or Retryable Runs
            try:
                pending_run = await self._fetch_next_pending_run()
                if pending_run:
                    logger.info(
                        f"Processing pending run {pending_run.id} for video {pending_run.video_id}"
                    )
                    exec_res = await pipeline.process_video(pending_run.video_id)
                    logger.info(
                        f"Completed run {pending_run.id} with status {exec_res.status.value}"
                    )
            except Exception as ex:
                logger.error(f"Error processing run: {ex}")

            await asyncio.sleep(self.poll_interval)

    async def _fetch_next_pending_run(self) -> ProcessingRunModel | None:
        """Fetch and reserve next pending processing run."""
        if not self.session_factory:
            return None
        async with self.session_factory() as session:
            stmt = (
                select(ProcessingRunModel)
                .where(ProcessingRunModel.status == ProcessingRunStatus.PENDING)
                .order_by(ProcessingRunModel.created_at.asc())
                .limit(1)
            )
            res = await session.execute(stmt)
            return res.scalar_one_or_none()

    def stop(self) -> None:
        """Signal worker to stop gracefully."""
        logger.info(f"Stopping Aegis Worker {self.worker_id}...")
        self._running = False


async def main() -> None:
    """Entry point for worker process."""
    worker = WorkerApp()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, worker.stop)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
