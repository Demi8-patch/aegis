"""Stage 10: Publication Stage - Atomic verification gate and publication transition."""

import logging
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.audit import AuditEventModel
from aegis_database.models.embedding import EmbeddingModel
from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_database.repositories.knowledge_repo import (
    KnowledgeItemRepository,
    KnowledgePackageRepository,
)
from aegis_domain.enums import (
    ArtifactType,
    AuditEventType,
    KnowledgePackageStatus,
    ValidationStatus,
)
from aegis_domain.errors import PublicationGateError
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class PublicationResult:
    """Result of the publication stage."""

    package_id: uuid.UUID
    status: KnowledgePackageStatus
    published_at: datetime | None
    is_published: bool
    checks_passed: dict[str, bool] = field(default_factory=dict)
    reasons: list[str] = field(default_factory=list)


class PublicationStage:
    """Stage 10: Atomic publication gate verifying validity, artifacts, and search indices before publishing."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
    ) -> None:
        self.session = session
        self.storage = storage
        self.package_repo = KnowledgePackageRepository(session)
        self.item_repo = KnowledgeItemRepository(session)
        self.artifact_repo = ArtifactRepository(session)

    async def execute(
        self,
        package_id: uuid.UUID,
        strict: bool = True,
    ) -> PublicationResult:
        """Evaluate the publication gate and atomically publish the package if valid."""
        checks: dict[str, bool] = {
            "package_exists": False,
            "package_valid": False,
            "artifacts_exist": False,
            "embeddings_exist": False,
            "lexical_index_exists": False,
        }
        reasons: list[str] = []

        # 1. Verify Package Exists
        package = await self.package_repo.get_by_id(package_id)
        if not package:
            msg = f"Package {package_id} does not exist"
            reasons.append(msg)
            if strict:
                raise PublicationGateError(str(package_id), msg, checks)
            return PublicationResult(
                package_id=package_id,
                status=KnowledgePackageStatus.DRAFT,
                published_at=None,
                is_published=False,
                checks_passed=checks,
                reasons=reasons,
            )
        checks["package_exists"] = True

        # 2. Verify Package Validity
        if package.validation_status == ValidationStatus.VALID:
            checks["package_valid"] = True
        else:
            reasons.append(
                f"Package validation status is {package.validation_status.value} (must be VALID)"
            )

        # 3. Verify Required Artifacts Exist in Database & Storage
        stmt_artifacts = select(ArtifactModel).where(
            ArtifactModel.artifact_type == ArtifactType.KNOWLEDGE_PACKAGE.value
        )
        res_artifacts = await self.session.execute(stmt_artifacts)
        artifacts = res_artifacts.scalars().all()
        # Ensure at least one knowledge package artifact exists
        if artifacts:
            # Check physical existence for the latest package artifact
            latest_artifact = artifacts[-1]
            artifact_exists = await self.storage.exists(latest_artifact.content_hash)
            if artifact_exists:
                checks["artifacts_exist"] = True
            else:
                reasons.append(
                    f"Physical storage artifact {latest_artifact.content_hash} missing in storage"
                )
        else:
            reasons.append("No KNOWLEDGE_PACKAGE artifact found in database")

        # 4. Verify Embeddings and Lexical Index for All Items
        items = await self.item_repo.list_by_package(package_id)
        if items:
            item_ids = [item.id for item in items]
            stmt_emb = select(EmbeddingModel).where(EmbeddingModel.knowledge_item_id.in_(item_ids))
            res_emb = await self.session.execute(stmt_emb)
            embeddings = res_emb.scalars().all()

            if len(embeddings) >= len(items):
                checks["embeddings_exist"] = True
            else:
                reasons.append(
                    f"Item count ({len(items)}) exceeds embedding count ({len(embeddings)})"
                )

            # Check search_text
            missing_text = [
                e for e in embeddings if not e.search_text or not str(e.search_text).strip()
            ]
            if not missing_text and checks["embeddings_exist"]:
                checks["lexical_index_exists"] = True
            else:
                reasons.append("One or more embeddings lack lexical search_text")
        else:
            # If package has no items, treat as invalid
            reasons.append("Package contains zero knowledge items")

        # Evaluate all checks
        all_passed = all(checks.values())

        if not all_passed:
            package.status = KnowledgePackageStatus.DRAFT
            await self.session.commit()
            if strict:
                raise PublicationGateError(
                    package_id=str(package_id),
                    reason="; ".join(reasons),
                    checks=checks,
                )
            return PublicationResult(
                package_id=package_id,
                status=KnowledgePackageStatus.DRAFT,
                published_at=None,
                is_published=False,
                checks_passed=checks,
                reasons=reasons,
            )

        # Atomic Publication Transition
        now = datetime.now(UTC)
        package.status = KnowledgePackageStatus.PUBLISHED
        package.published_at = now

        # Create audit event
        audit = AuditEventModel(
            id=uuid.uuid4(),
            event_type=AuditEventType.PACKAGE_PUBLISHED,
            entity_type="knowledge_package",
            entity_id=package_id,
            actor="pipeline",
            payload={
                "action": "publish_knowledge_package",
                "video_id": str(package.video_id),
                "package_version": package.package_version,
                "item_count": len(items),
                "checks": checks,
            },
            created_at=now,
        )
        self.session.add(audit)
        await self.session.commit()

        logger.info(f"Successfully published knowledge package {package_id} at {now.isoformat()}")

        return PublicationResult(
            package_id=package_id,
            status=KnowledgePackageStatus.PUBLISHED,
            published_at=now,
            is_published=True,
            checks_passed=checks,
            reasons=[],
        )
