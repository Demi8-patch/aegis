"""Pipeline orchestrator graph managing end-to-end execution, leases, and stage runs."""

import hashlib
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.stage import StageRunModel
from aegis_database.repositories.run_repo import ProcessingRunRepository
from aegis_database.repositories.stage_repo import StageRunRepository
from aegis_database.repositories.video_repo import VideoRepository
from aegis_domain.enums import (
    PipelineStage,
    ProcessingRunStatus,
    SourceType,
    StageRunStatus,
    ValidationStatus,
)
from aegis_pipeline.idempotency import generate_operation_key
from aegis_pipeline.stages.acquire import AcquireStage
from aegis_pipeline.stages.discover import DiscoverResult, DiscoverStage
from aegis_pipeline.stages.enhancement import EnhancementStage
from aegis_pipeline.stages.evidence import EvidenceStage
from aegis_pipeline.stages.evidence_binding import EvidenceBindingStage
from aegis_pipeline.stages.extraction import ExtractionStage
from aegis_pipeline.stages.indexing import IndexingResult, IndexingStage
from aegis_pipeline.stages.packaging import PackagingResult, PackagingStage
from aegis_pipeline.stages.publication import PublicationResult, PublicationStage
from aegis_pipeline.stages.segmentation import SegmentationStage
from aegis_pipeline.stages.validation import ValidationStage
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.interfaces import (
    EmbeddingProvider,
    KnowledgeExtractor,
    SourceProvider,
)
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class PipelineExecutionResult:
    """End-to-end pipeline execution result for a single video."""

    video_id: uuid.UUID
    processing_run_id: uuid.UUID
    status: ProcessingRunStatus
    package_result: PackagingResult | None
    indexing_result: IndexingResult | None = None
    publication_result: PublicationResult | None = None
    error: str | None = None


class AegisPipeline:
    """Orchestrator graph coordinating all pipeline stages with durable state in PostgreSQL."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        storage: StorageBackend,
        source_provider: SourceProvider,
        extractor: KnowledgeExtractor,
        embedding_provider: EmbeddingProvider | None = None,
        pipeline_version: str = "1.0.0",
        schema_version: str = "1.0.0",
        worker_id: str = "worker-default",
    ) -> None:
        self.session_factory = session_factory
        self.storage = storage
        self.source_provider = source_provider
        self.extractor = extractor
        self.embedding_provider = embedding_provider or OpenAIEmbeddingProvider(mock_mode=True)
        self.pipeline_version = pipeline_version
        self.schema_version = schema_version
        self.worker_id = worker_id

    @classmethod
    def compute_source_fingerprint(
        cls, video_url: str, metadata: dict[str, Any] | None = None
    ) -> str:
        """Compute deterministic SHA256 source fingerprint."""
        raw = f"{video_url}:{json_str}" if (json_str := str(metadata or {})) else video_url
        return hashlib.sha256(raw.encode("utf-8")).hexdigest().lower()

    async def ingest_playlist(
        self,
        playlist_url: str,
        source_type: SourceType = SourceType.YOUTUBE,
    ) -> tuple[DiscoverResult, list[PipelineExecutionResult]]:
        """Ingest a full playlist and process all its member videos."""
        async with self.session_factory() as session:
            discover_stage = DiscoverStage(
                session=session,
                storage=self.storage,
                source_provider=self.source_provider,
                schema_version=self.schema_version,
            )
            disc_result = await discover_stage.execute(playlist_url, source_type=source_type)

        results: list[PipelineExecutionResult] = []
        for vid_id in disc_result.video_ids:
            res = await self.process_video(vid_id)
            results.append(res)

        return disc_result, results

    async def process_video(
        self,
        video_id: uuid.UUID,
    ) -> PipelineExecutionResult:
        """Execute full compilation pipeline (Acquire -> Package) for a video."""
        async with self.session_factory() as session:
            video_repo = VideoRepository(session)
            video = await video_repo.get_by_id(video_id)
            if not video:
                raise ValueError(f"Video {video_id} not found")

            fingerprint = self.compute_source_fingerprint(video.url, video.source_metadata)

            # 1. Create or get ProcessingRun
            run_repo = ProcessingRunRepository(session)
            run = await run_repo.get_by_identity(
                video_id=video_id,
                source_fingerprint=fingerprint,
                pipeline_version=self.pipeline_version,
                schema_version=self.schema_version,
            )

            if not run:
                run = ProcessingRunModel(
                    id=uuid.uuid4(),
                    video_id=video_id,
                    source_fingerprint=fingerprint,
                    pipeline_version=self.pipeline_version,
                    schema_version=self.schema_version,
                    status=ProcessingRunStatus.RUNNING,
                    started_at=datetime.now(UTC),
                )
                await run_repo.create(run)
            else:
                run.status = ProcessingRunStatus.RUNNING
                run.started_at = datetime.now(UTC)

            await session.commit()
            processing_run_id = run.id

        # Stages execution loop
        try:
            # Stage 2: ACQUIRE
            async with self.session_factory() as session:
                acquire_stage = AcquireStage(
                    session=session,
                    storage=self.storage,
                    source_provider=self.source_provider,
                    schema_version=self.schema_version,
                )
                acq_result = await self._run_stage(
                    session=session,
                    processing_run_id=processing_run_id,
                    stage_name=PipelineStage.ACQUIRE.value,
                    source_fingerprint=fingerprint,
                    execute_fn=lambda: acquire_stage.execute(video_id),
                )

            # Stage 3: EVIDENCE
            async with self.session_factory() as session:
                evidence_stage = EvidenceStage(
                    session=session,
                    storage=self.storage,
                    schema_version=self.schema_version,
                )
                ev_result = await self._run_stage(
                    session=session,
                    processing_run_id=processing_run_id,
                    stage_name=PipelineStage.BIND_EVIDENCE.value,
                    source_fingerprint=fingerprint,
                    execute_fn=lambda: evidence_stage.execute(
                        video_id=video_id,
                        transcript_artifact_id=acq_result.transcript_artifact_id,
                        metadata_artifact_id=acq_result.metadata_artifact_id,
                    ),
                )

            # Stage 4: SEGMENT
            async with self.session_factory() as session:
                seg_stage = SegmentationStage(
                    session=session,
                    storage=self.storage,
                    schema_version=self.schema_version,
                )
                seg_result = await self._run_stage(
                    session=session,
                    processing_run_id=processing_run_id,
                    stage_name=PipelineStage.SEGMENT.value,
                    source_fingerprint=fingerprint,
                    execute_fn=lambda: seg_stage.execute(
                        video_id=video_id,
                        evidence_timeline_artifact_id=ev_result.evidence_timeline_artifact_id,
                    ),
                )

            # Stage 5: EXTRACT
            async with self.session_factory() as session:
                extract_stage = ExtractionStage(
                    session=session,
                    storage=self.storage,
                    extractor=self.extractor,
                    schema_version=self.schema_version,
                )
                extract_result = await self._run_stage(
                    session=session,
                    processing_run_id=processing_run_id,
                    stage_name=PipelineStage.EXTRACT.value,
                    source_fingerprint=fingerprint,
                    execute_fn=lambda: extract_stage.execute(
                        video_id=video_id,
                        segment_map_artifact_id=seg_result.segment_map_artifact_id,
                    ),
                )

            # Stage 6: EVIDENCE BINDING
            async with self.session_factory() as session:
                binding_stage = EvidenceBindingStage(
                    session=session,
                    storage=self.storage,
                    schema_version=self.schema_version,
                )
                binding_result = await binding_stage.execute(
                    video_id=video_id,
                    normalized_extraction_artifact_id=extract_result.normalized_extraction_artifact_id,
                    evidence_timeline_artifact_id=ev_result.evidence_timeline_artifact_id,
                )

            # Stage 7: ENHANCE
            enhancement_stage = EnhancementStage()
            enhancement_result = enhancement_stage.execute(binding_result)

            # Stage 8: VALIDATE
            async with self.session_factory() as session:
                val_stage = ValidationStage(session=session)
                val_result = await val_stage.execute(enhancement_result)

            # Stage 9: PACKAGE
            async with self.session_factory() as session:
                pkg_stage = PackagingStage(
                    session=session,
                    storage=self.storage,
                    pipeline_version=self.pipeline_version,
                    schema_version=self.schema_version,
                )
                pkg_result = await self._run_stage(
                    session=session,
                    processing_run_id=processing_run_id,
                    stage_name="PACKAGE",
                    source_fingerprint=fingerprint,
                    execute_fn=lambda: pkg_stage.execute(
                        validation_result=val_result,
                        processing_run_id=processing_run_id,
                        source_fingerprint=fingerprint,
                    ),
                )

            idx_result = None
            pub_result = None

            # Stage 10: INDEX & Stage 11: PUBLISH (if valid)
            if val_result.validation_status == ValidationStatus.VALID:
                async with self.session_factory() as session:
                    idx_stage = IndexingStage(
                        session=session,
                        embedding_provider=self.embedding_provider,
                        pipeline_version=self.pipeline_version,
                        schema_version=self.schema_version,
                    )
                    idx_result = await self._run_stage(
                        session=session,
                        processing_run_id=processing_run_id,
                        stage_name=PipelineStage.INDEX.value,
                        source_fingerprint=fingerprint,
                        execute_fn=lambda: idx_stage.execute(pkg_result.package_id),
                    )

                async with self.session_factory() as session:
                    pub_stage = PublicationStage(
                        session=session,
                        storage=self.storage,
                    )
                    pub_result = await self._run_stage(
                        session=session,
                        processing_run_id=processing_run_id,
                        stage_name=PipelineStage.PUBLISH.value,
                        source_fingerprint=fingerprint,
                        execute_fn=lambda: pub_stage.execute(pkg_result.package_id, strict=False),
                    )

            # Complete processing run
            run_status = (
                ProcessingRunStatus.COMPLETED
                if (pub_result and pub_result.is_published)
                else ProcessingRunStatus.NEEDS_REVIEW
            )
            async with self.session_factory() as session:
                run_repo = ProcessingRunRepository(session)
                run = await run_repo.get_by_id(processing_run_id)
                if run:
                    run.status = run_status
                    run.completed_at = datetime.now(UTC)
                    await session.commit()

            return PipelineExecutionResult(
                video_id=video_id,
                processing_run_id=processing_run_id,
                status=run_status,
                package_result=pkg_result,
                indexing_result=idx_result,
                publication_result=pub_result,
            )

        except Exception as ex:
            logger.exception(f"Pipeline execution failed for video {video_id}: {ex}")
            async with self.session_factory() as session:
                run_repo = ProcessingRunRepository(session)
                run = await run_repo.get_by_id(processing_run_id)
                if run:
                    run.status = ProcessingRunStatus.FAILED_PERMANENT
                    run.error_code = type(ex).__name__
                    run.error_detail = {"message": str(ex)}
                    run.completed_at = datetime.now(UTC)
                    await session.commit()

            return PipelineExecutionResult(
                video_id=video_id,
                processing_run_id=processing_run_id,
                status=ProcessingRunStatus.FAILED_PERMANENT,
                package_result=None,
                error=str(ex),
            )

    async def _run_stage(
        self,
        session: AsyncSession,
        processing_run_id: uuid.UUID,
        stage_name: str,
        source_fingerprint: str,
        execute_fn: Any,
    ) -> Any:
        """Run a stage with idempotency operation key and StageRun record updates."""
        op_key = generate_operation_key(
            source_fingerprint=source_fingerprint,
            stage_name=stage_name,
            stage_version=self.pipeline_version,
            config_hash=hashlib.sha256(self.pipeline_version.encode()).hexdigest()[:16],
            provider="aegis",
            model="default",
            schema_version=self.schema_version,
        )
        logger.debug(f"Executing stage {stage_name} with operation_key={op_key}")

        stage_repo = StageRunRepository(session)

        # Create or update StageRun
        stage_run = await stage_repo.get_by_stage_identity(
            processing_run_id=processing_run_id,
            stage_name=stage_name,
            stage_version=self.pipeline_version,
        )
        if not stage_run:
            stage_run = StageRunModel(
                id=uuid.uuid4(),
                processing_run_id=processing_run_id,
                stage_name=stage_name,
                stage_version=self.pipeline_version,
                status=StageRunStatus.RUNNING,
                attempt_count=1,
                worker_id=self.worker_id,
                started_at=datetime.now(UTC),
            )
            await stage_repo.create(stage_run)
        else:
            stage_run.status = StageRunStatus.RUNNING
            stage_run.attempt_count += 1
            stage_run.worker_id = self.worker_id

        await session.commit()

        try:
            result = await execute_fn()
            stage_run.status = StageRunStatus.COMPLETED
            stage_run.completed_at = datetime.now(UTC)
            await session.commit()
            return result
        except Exception as ex:
            stage_run.status = StageRunStatus.FAILED_PERMANENT
            stage_run.error_code = type(ex).__name__
            stage_run.error_detail = {"message": str(ex)}
            stage_run.completed_at = datetime.now(UTC)
            await session.commit()
            raise
