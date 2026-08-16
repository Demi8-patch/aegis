"""Unit tests for EvidenceBindingStage."""

import json
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from aegis_database.models.artifact import ArtifactModel
from aegis_domain.enums import ArtifactType, EvidenceSupport
from aegis_pipeline.stages.evidence_binding import EvidenceBindingStage
from aegis_storage.memory import MemoryStorageBackend


@pytest.mark.asyncio
async def test_evidence_binding_matching(
    db_session: AsyncSession,
    storage_backend: MemoryStorageBackend,
):
    """Verify evidence binding evaluates SUPPORTED vs UNSUPPORTED claims."""
    stage = EvidenceBindingStage(session=db_session, storage=storage_backend)

    ev_id_1 = str(uuid.uuid4())
    ev_id_2 = str(uuid.uuid4())

    timeline = [
        {
            "id": ev_id_1,
            "evidence_type": "TRANSCRIPT",
            "start_seconds": 0.0,
            "end_seconds": 10.0,
            "content": "PostgreSQL with pgvector enables hybrid vector and lexical search.",
        },
        {
            "id": ev_id_2,
            "evidence_type": "TRANSCRIPT",
            "start_seconds": 10.0,
            "end_seconds": 20.0,
            "content": "Aegis pipelines use deterministic operation keys for idempotency.",
        },
    ]
    t_bytes = json.dumps(timeline).encode("utf-8")
    t_uri, t_hash, t_size = await storage_backend.store(t_bytes)
    t_art = ArtifactModel(
        id=uuid.uuid4(),
        artifact_type=ArtifactType.EVIDENCE_TIMELINE.value,
        content_hash=t_hash,
        storage_uri=t_uri,
        mime_type="application/json",
        size_bytes=t_size,
        schema_version="1.0.0",
        producer_stage="EVIDENCE",
    )
    db_session.add(t_art)

    extractions = {
        "summary": {"brief": "Summary"},
        "classification": {"domain": "Database"},
        "concepts": [
            {
                "title": "PostgreSQL pgvector Hybrid Search",
                "definition": "PostgreSQL with pgvector provides hybrid search.",
                "_segment": {"evidence_ids": [ev_id_1]},
            },
            {
                "title": "Quantum Teleportation Engine",
                "definition": "Unrelated claim with no evidence whatsoever in video.",
                "_segment": {"evidence_ids": []},
            },
        ],
        "facts": [
            {
                "statement": "Deterministic operation keys ensure idempotency.",
                "_segment": {"evidence_ids": [ev_id_2]},
            }
        ],
        "procedures": [],
        "rules": [],
        "examples": [],
        "prerequisites": [],
        "outcomes": [],
        "relationships": [],
    }
    e_bytes = json.dumps(extractions).encode("utf-8")
    e_uri, e_hash, e_size = await storage_backend.store(e_bytes)
    e_art = ArtifactModel(
        id=uuid.uuid4(),
        artifact_type=ArtifactType.NORMALIZED_EXTRACTION.value,
        content_hash=e_hash,
        storage_uri=e_uri,
        mime_type="application/json",
        size_bytes=e_size,
        schema_version="1.0.0",
        producer_stage="EXTRACT",
    )
    db_session.add(e_art)
    await db_session.commit()

    result = await stage.execute(
        video_id=uuid.uuid4(),
        normalized_extraction_artifact_id=e_art.id,
        evidence_timeline_artifact_id=t_art.id,
    )

    assert len(result.bound_items) == 3

    # Check postgresql concept is supported
    pg_item = next(i for i in result.bound_items if "PostgreSQL" in i.title)
    assert pg_item.evidence_support in (
        EvidenceSupport.SUPPORTED,
        EvidenceSupport.PARTIALLY_SUPPORTED,
    )
    assert ev_id_1 in pg_item.evidence_ids
    assert pg_item.confidence > 0.7

    # Check quantum concept is unsupported
    quantum_item = next(i for i in result.bound_items if "Quantum" in i.title)
    assert quantum_item.evidence_support == EvidenceSupport.UNSUPPORTED
    assert quantum_item.confidence <= 0.5
