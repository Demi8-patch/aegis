"""Stage 9: Packaging Stage - Assembles and persists immutable KnowledgePackages and artifacts."""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.knowledge import (
    KnowledgeItemModel,
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
)
from aegis_database.repositories.artifact_repo import ArtifactRepository
from aegis_database.repositories.knowledge_repo import (
    KnowledgeItemRepository,
    KnowledgePackageRepository,
    KnowledgeRelationshipRepository,
)
from aegis_domain.enums import (
    ArtifactType,
    KnowledgePackageStatus,
    RelationshipType,
    ValidationStatus,
)
from aegis_domain.value_objects import ContentHash
from aegis_pipeline.stages.validation import ValidationResult
from aegis_storage.base import StorageBackend

logger = logging.getLogger(__name__)


@dataclass
class PackagingResult:
    """Result of the packaging stage."""

    package_id: uuid.UUID
    package_version: int
    package_artifact_id: uuid.UUID
    item_count: int
    relationship_count: int
    validation_status: ValidationStatus


class PackagingStage:
    """Stage 9: Packages validated knowledge items and relationships into versioned DB records and storage artifacts."""

    def __init__(
        self,
        session: AsyncSession,
        storage: StorageBackend,
        pipeline_version: str = "1.0.0",
        schema_version: str = "1.0.0",
    ) -> None:
        self.session = session
        self.storage = storage
        self.pipeline_version = pipeline_version
        self.schema_version = schema_version
        self.package_repo = KnowledgePackageRepository(session)
        self.item_repo = KnowledgeItemRepository(session)
        self.rel_repo = KnowledgeRelationshipRepository(session)
        self.artifact_repo = ArtifactRepository(session)

    async def _get_next_package_version(self, video_id: uuid.UUID) -> int:
        """Determine next sequential package version for this video."""
        stmt = (
            select(KnowledgePackageModel.package_version)
            .where(KnowledgePackageModel.video_id == video_id)
            .order_by(KnowledgePackageModel.package_version.desc())
            .limit(1)
        )
        res = await self.session.execute(stmt)
        latest_version = res.scalar_one_or_none()
        return (latest_version or 0) + 1

    async def execute(
        self,
        validation_result: ValidationResult,
        processing_run_id: uuid.UUID,
        source_fingerprint: str,
    ) -> PackagingResult:
        """Assemble and persist the versioned knowledge package."""
        video_id = validation_result.video_id
        pkg_version = await self._get_next_package_version(video_id)
        package_id = uuid.uuid4()

        pkg_status = (
            KnowledgePackageStatus.PUBLISHED
            if validation_result.validation_status == ValidationStatus.VALID
            else KnowledgePackageStatus.DRAFT
        )

        now = datetime.now(UTC)
        published_at = now if pkg_status == KnowledgePackageStatus.PUBLISHED else None

        # 1. Create KnowledgePackageModel
        package_model = KnowledgePackageModel(
            id=package_id,
            video_id=video_id,
            processing_run_id=processing_run_id,
            package_version=pkg_version,
            status=pkg_status,
            source_fingerprint=source_fingerprint,
            pipeline_version=self.pipeline_version,
            schema_version=self.schema_version,
            published_at=published_at,
            confidence=validation_result.confidence,
            validation_status=validation_result.validation_status,
            summary=validation_result.summary,
            classification=validation_result.classification,
            created_at=now,
        )
        self.session.add(package_model)

        # 2. Create KnowledgeItemModels
        title_to_item_id: dict[str, uuid.UUID] = {}
        items_payload = []

        for item in validation_result.validated_items:
            item_id = uuid.uuid4()
            title_to_item_id[item.title.lower()] = item_id

            item_model = KnowledgeItemModel(
                id=item_id,
                package_id=package_id,
                item_type=item.item_type,
                title=item.title,
                content=item.content,
                confidence=item.confidence,
                validation_status=validation_result.validation_status,
                evidence_ids=item.evidence_ids,
                evidence_support=item.evidence_support,
                created_at=now,
            )
            self.session.add(item_model)

            items_payload.append(
                {
                    "id": str(item_id),
                    "type": item.item_type.value,
                    "title": item.title,
                    "content": item.content,
                    "confidence": item.confidence,
                    "evidence_support": item.evidence_support.value,
                    "evidence_ids": item.evidence_ids,
                }
            )

        # 3. Create KnowledgeRelationshipModels
        rels_payload = []
        for rel in validation_result.validated_relationships:
            src_id = title_to_item_id.get(rel.source_title.lower())
            tgt_id = title_to_item_id.get(rel.target_title.lower())

            if src_id and tgt_id and src_id != tgt_id:
                rel_id = uuid.uuid4()
                rel_type_enum = (
                    RelationshipType(rel.relationship_type)
                    if rel.relationship_type in RelationshipType.__members__.values()
                    else RelationshipType.RELATES_TO
                )
                rel_model = KnowledgeRelationshipModel(
                    id=rel_id,
                    package_id=package_id,
                    source_item_id=src_id,
                    target_item_id=tgt_id,
                    relationship_type=rel_type_enum,
                    confidence=rel.confidence,
                    metadata_=rel.metadata,
                    created_at=now,
                )
                self.session.add(rel_model)

                rels_payload.append(
                    {
                        "id": str(rel_id),
                        "source_item_id": str(src_id),
                        "target_item_id": str(tgt_id),
                        "relationship_type": rel_type_enum.value,
                        "confidence": rel.confidence,
                        "metadata": rel.metadata,
                    }
                )

        await self.session.commit()

        # 4. Assemble and store complete immutable KNOWLEDGE_PACKAGE artifact
        package_export = {
            "identity": {
                "package_id": str(package_id),
                "video_id": str(video_id),
                "processing_run_id": str(processing_run_id),
                "package_version": pkg_version,
                "pipeline_version": self.pipeline_version,
                "schema_version": self.schema_version,
                "source_fingerprint": source_fingerprint,
                "created_at": now.isoformat(),
            },
            "summary": validation_result.summary,
            "classification": validation_result.classification,
            "validation": {
                "status": validation_result.validation_status.value,
                "confidence": validation_result.confidence,
                "errors": validation_result.validation_errors,
            },
            "knowledge_items": items_payload,
            "relationships": rels_payload,
        }

        pkg_bytes = json.dumps(package_export, sort_keys=True, indent=2).encode("utf-8")
        pkg_hash = ContentHash.from_bytes(pkg_bytes).value

        storage_uri, c_hash, size_bytes = await self.storage.store(
            data=pkg_bytes,
            content_hash=pkg_hash,
            mime_type="application/json",
        )

        artifact_model = ArtifactModel(
            id=uuid.uuid4(),
            artifact_type=ArtifactType.KNOWLEDGE_PACKAGE.value,
            content_hash=c_hash,
            storage_uri=storage_uri,
            mime_type="application/json",
            size_bytes=size_bytes,
            schema_version=self.schema_version,
            producer_stage="PACKAGE",
            created_at=now,
        )
        await self.artifact_repo.create(artifact_model)
        await self.session.commit()

        return PackagingResult(
            package_id=package_id,
            package_version=pkg_version,
            package_artifact_id=artifact_model.id,
            item_count=len(items_payload),
            relationship_count=len(rels_payload),
            validation_status=validation_result.validation_status,
        )
