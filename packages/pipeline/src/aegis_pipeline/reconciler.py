"""Reconciliation service for detecting and healing broken/abandoned states."""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_database.repositories.audit_repo import AuditEventRepository
from aegis_database.repositories.idempotency_repo import IdempotencyRepository
from aegis_database.repositories.review_repo import ReviewTaskRepository
from aegis_database.repositories.stage_repo import StageRunRepository
from aegis_domain.enums import (
    AuditEventType,
    IdempotencyStatus,
    ReviewTaskStatus,
    StageRunStatus,
)
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class ReconciliationReport:
    """Summary of reconciliation execution results."""

    recovered_idempotency_leases: int = 0
    recovered_stage_runs: int = 0
    missing_artifacts_detected: int = 0
    review_tasks_created: int = 0
    actions: list[dict[str, Any]] = field(default_factory=list)


class ReconcilerService:
    """Durable reconciliation service for detecting orphaned state and broken leases."""

    def __init__(
        self,
        session: AsyncSession,
        storage_backend: StorageBackend | None = None,
    ) -> None:
        self.session = session
        self.storage = storage_backend
        self.idempotency_repo = IdempotencyRepository(session)
        self.stage_repo = StageRunRepository(session)
        self.artifact_repo = ArtifactRepository(session)
        self.review_repo = ReviewTaskRepository(session)
        self.audit_repo = AuditEventRepository(session)

    async def reconcile_expired_leases(self) -> int:
        """Find active idempotency records with expired leases and mark them FAILED_RETRYABLE."""
        now = datetime.now(UTC)
        expired_records = await self.idempotency_repo.list_expired_leases(current_time=now)
        recovered_count = 0

        for record in expired_records:
            record.status = IdempotencyStatus.FAILED_RETRYABLE
            record.error_code = "LEASE_EXPIRED"
            record.error_detail = {
                "message": "Worker abandoned or crashed; lease expired and reset by reconciler",
                "abandoned_worker_id": record.worker_id,
            }
            record.lease_expires_at = None
            record.updated_at = now

            await self.audit_repo.log_event(
                event_type=AuditEventType.RECONCILIATION_ACTION,
                entity_type="IdempotencyRecord",
                entity_id=record.id,
                actor="reconciler",
                payload={
                    "action": "reset_expired_lease",
                    "operation_key": record.operation_key,
                    "previous_worker": record.worker_id,
                },
            )
            recovered_count += 1

        if recovered_count > 0:
            await self.session.commit()
        return recovered_count

    async def reconcile_stage_runs(self) -> int:
        """Find stage runs stuck in RUNNING with expired leases and transition to FAILED_RETRYABLE."""
        now = datetime.now(UTC)
        expired_stages = await self.stage_repo.list_expired_leases(current_time=now)
        recovered_count = 0

        for stage in expired_stages:
            stage.status = StageRunStatus.FAILED_RETRYABLE
            stage.error_code = "WORKER_LEASE_EXPIRED"
            stage.error_detail = {
                "message": "Worker lease expired during stage execution; marked retryable",
                "previous_worker": stage.worker_id,
            }
            stage.lease_expires_at = None

            await self.audit_repo.log_event(
                event_type=AuditEventType.RECONCILIATION_ACTION,
                entity_type="StageRun",
                entity_id=stage.id,
                actor="reconciler",
                payload={
                    "action": "reset_expired_stage_run",
                    "stage_name": stage.stage_name,
                    "previous_worker": stage.worker_id,
                },
            )
            recovered_count += 1

        if recovered_count > 0:
            await self.session.commit()
        return recovered_count

    async def reconcile_missing_artifacts(self, limit: int = 100) -> tuple[int, int]:
        """Verify that artifacts recorded in the database exist in storage."""
        if self.storage is None:
            return 0, 0

        artifacts = await self.artifact_repo.list_all(limit=limit)
        missing_count = 0
        tasks_created = 0

        for art in artifacts:
            exists = await self.storage.exists(art.storage_uri)
            if not exists:
                missing_count += 1
                task = await self.review_repo.create(
                    self.review_repo.model(
                        id=uuid.uuid4(),
                        entity_type="Artifact",
                        entity_id=art.id,
                        reason=f"Missing storage artifact at URI: {art.storage_uri}",
                        status=ReviewTaskStatus.PENDING,
                        details={
                            "content_hash": art.content_hash,
                            "artifact_type": art.artifact_type,
                            "storage_uri": art.storage_uri,
                        },
                    )
                )
                tasks_created += 1
                await self.audit_repo.log_event(
                    event_type=AuditEventType.RECONCILIATION_ACTION,
                    entity_type="Artifact",
                    entity_id=art.id,
                    actor="reconciler",
                    payload={"action": "missing_artifact_review_task", "task_id": str(task.id)},
                )

        if missing_count > 0:
            await self.session.commit()
        return missing_count, tasks_created

    async def run_full_reconciliation(self) -> ReconciliationReport:
        """Run all reconciliation checks."""
        recovered_idemp = await self.reconcile_expired_leases()
        recovered_stages = await self.reconcile_stage_runs()
        missing_arts, tasks_created = await self.reconcile_missing_artifacts()

        return ReconciliationReport(
            recovered_idempotency_leases=recovered_idemp,
            recovered_stage_runs=recovered_stages,
            missing_artifacts_detected=missing_arts,
            review_tasks_created=tasks_created,
        )
