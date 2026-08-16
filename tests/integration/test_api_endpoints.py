"""Integration tests for FastAPI REST API endpoints."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from aegis_api.dependencies import (
    set_embedding_provider,
    set_extractor,
    set_retrieval_service,
    set_session_factory,
    set_source_provider,
    set_storage,
)
from aegis_api.main import app
from aegis_database.models.artifact import ArtifactModel
from aegis_database.models.embedding import EmbeddingModel
from aegis_database.models.evidence import EvidenceModel
from aegis_database.models.knowledge import (
    KnowledgeItemModel,
    KnowledgePackageModel,
    KnowledgeRelationshipModel,
)
from aegis_database.models.review import ReviewTaskModel
from aegis_database.models.run import ProcessingRunModel
from aegis_database.models.source import SourceModel
from aegis_database.models.video import VideoModel
from aegis_domain.enums import (
    ArtifactType,
    EvidenceSupport,
    EvidenceType,
    KnowledgeItemType,
    KnowledgePackageStatus,
    ProcessingRunStatus,
    RelationshipType,
    ReviewTaskStatus,
    SourceStatus,
    SourceType,
    ValidationStatus,
)
from aegis_providers.embedding import OpenAIEmbeddingProvider
from aegis_providers.interfaces import (
    DiscoveredPlaylistMetadata,
    DiscoveredVideoMetadata,
    SourceProvider,
)
from aegis_providers.openai_extractor import OpenAIKnowledgeExtractor
from aegis_retrieval.engine import HybridRetrievalEngine
from aegis_storage.memory import MemoryStorageBackend


class MockSourceProvider(SourceProvider):
    """Mock source provider for API tests."""

    async def discover_playlist(self, playlist_url: str) -> DiscoveredPlaylistMetadata:
        vid1 = DiscoveredVideoMetadata(
            external_video_id="v_api_1",
            url="https://youtube.com/watch?v=v_api_1",
            title="FastAPI Integration 1",
            duration_seconds=300,
            published_at="2026-08-01T00:00:00Z",
            language="en",
            raw_metadata={"views": 500},
        )
        return DiscoveredPlaylistMetadata(
            external_playlist_id="PL_API_TEST",
            url=playlist_url,
            title="API Test Playlist",
            description="Test description",
            channel_id="UC_API",
            channel_title="API Channel",
            videos=[vid1],
            raw_metadata={},
        )

    async def discover_video(self, video_url: str) -> DiscoveredVideoMetadata:
        return DiscoveredVideoMetadata(
            external_video_id="v_api_1",
            url=video_url,
            title="FastAPI Integration 1",
            duration_seconds=300,
            published_at="2026-08-01T00:00:00Z",
            language="en",
            raw_metadata={"views": 500},
        )

    async def acquire_captions(self, video_url: str) -> dict:
        return {
            "format": "json3",
            "events": [
                {
                    "tStartMs": 0,
                    "dDurationMs": 4000,
                    "segs": [{"utf8": "Welcome to the FastAPI and Aegis integration suite."}],
                }
            ],
        }


@pytest.fixture(autouse=True)
def setup_api_dependencies(
    session_factory: async_sessionmaker[AsyncSession],
    storage_backend: MemoryStorageBackend,
):
    """Configure API dependency singletons for each test."""
    set_session_factory(session_factory)
    set_storage(storage_backend)
    set_source_provider(MockSourceProvider())
    set_extractor(OpenAIKnowledgeExtractor(mock_mode=True))
    emb_provider = OpenAIEmbeddingProvider(mock_mode=True)
    set_embedding_provider(emb_provider)
    set_retrieval_service(
        HybridRetrievalEngine(
            session_factory=session_factory,
            embedding_provider=emb_provider,
        )
    )


@pytest.mark.asyncio
async def test_health_and_root_endpoints():
    """Verify /health and root endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/health")
        assert res.status_code == 200
        assert res.json()["status"] == "healthy"

        root_res = await client.get("/")
        assert root_res.status_code == 200
        assert "Aegis Knowledge Compiler API" in root_res.json()["service"]


@pytest.mark.asyncio
async def test_playlists_and_videos_api(session_factory: async_sessionmaker[AsyncSession]):
    """Verify playlist discovery, listing, detail, and video timeline endpoints."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Discover playlist
        disc_res = await client.post(
            "/api/v1/playlists/discover",
            json={"url": "https://youtube.com/playlist?list=PL_API_TEST"},
        )
        assert disc_res.status_code == 201
        data = disc_res.json()
        playlist_id = data["playlist_id"]
        assert len(data["video_ids"]) == 1
        video_id = data["video_ids"][0]

        # 2. List playlists
        list_res = await client.get("/api/v1/playlists")
        assert list_res.status_code == 200
        playlists = list_res.json()
        assert len(playlists) >= 1

        # 3. Get playlist detail
        detail_res = await client.get(f"/api/v1/playlists/{playlist_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["title"] == "API Test Playlist"
        assert len(detail["videos"]) == 1

        # 4. List videos
        v_res = await client.get(f"/api/v1/videos?playlist_id={playlist_id}")
        assert v_res.status_code == 200
        videos = v_res.json()
        assert len(videos) == 1
        assert videos[0]["id"] == video_id

        # 5. Get video detail
        v_detail = await client.get(f"/api/v1/videos/{video_id}")
        assert v_detail.status_code == 200
        assert v_detail.json()["title"] == "FastAPI Integration 1"

        # 6. Get video timeline
        t_res = await client.get(f"/api/v1/videos/{video_id}/timeline")
        assert t_res.status_code == 200


@pytest.mark.asyncio
async def test_runs_and_execution_api(session_factory: async_sessionmaker[AsyncSession]):
    """Verify trigger run, list runs, run detail, stage logs, and retry endpoints."""
    # Create video in DB
    async with session_factory() as session:
        src = SourceModel(
            id=uuid.uuid4(),
            source_type=SourceType.YOUTUBE,
            external_id="src_run_test",
            url="https://youtube.com/channel/run_test",
        )
        session.add(src)
        vid = VideoModel(
            id=uuid.uuid4(),
            source_id=src.id,
            external_video_id="vid_run_test",
            url="https://youtube.com/watch?v=vid_run_test",
            title="Video Run Test",
            source_status=SourceStatus.AVAILABLE,
        )
        session.add(vid)
        await session.commit()
        video_id = str(vid.id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Trigger run
        trigger_res = await client.post(
            "/api/v1/runs",
            json={"video_id": video_id},
        )
        assert trigger_res.status_code == 202
        run_data = trigger_res.json()
        run_id = run_data["processing_run_id"]
        assert run_data["status"] == "COMPLETED"
        assert run_data["is_published"] is True

        # 2. List runs
        runs_res = await client.get(f"/api/v1/runs?video_id={video_id}")
        assert runs_res.status_code == 200
        runs = runs_res.json()
        assert len(runs) >= 1

        # 3. Get run detail
        r_detail = await client.get(f"/api/v1/runs/{run_id}")
        assert r_detail.status_code == 200
        assert r_detail.json()["status"] == "COMPLETED"
        assert len(r_detail.json()["stage_runs"]) >= 5

        # 4. Get run stages
        stages_res = await client.get(f"/api/v1/runs/{run_id}/stages")
        assert stages_res.status_code == 200
        stages = stages_res.json()
        assert len(stages) >= 5

        # 5. Retry run
        retry_res = await client.post(f"/api/v1/runs/{run_id}/retry")
        assert retry_res.status_code == 202


@pytest.mark.asyncio
async def test_knowledge_and_evidence_api(session_factory: async_sessionmaker[AsyncSession]):
    """Verify knowledge packages, items, search, and evidence API endpoints."""
    async with session_factory() as session:
        src = SourceModel(
            id=uuid.uuid4(),
            source_type=SourceType.YOUTUBE,
            external_id="src_k_test",
            url="https://youtube.com/channel/k_test",
        )
        session.add(src)
        vid = VideoModel(
            id=uuid.uuid4(),
            source_id=src.id,
            external_video_id="vid_k_test",
            url="https://youtube.com/watch?v=vid_k_test",
            title="Knowledge Masterclass",
            source_status=SourceStatus.AVAILABLE,
        )
        session.add(vid)
        run = ProcessingRunModel(
            id=uuid.uuid4(),
            video_id=vid.id,
            source_fingerprint="fp_k_test",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            status=ProcessingRunStatus.COMPLETED,
        )
        session.add(run)
        pkg = KnowledgePackageModel(
            id=uuid.uuid4(),
            video_id=vid.id,
            processing_run_id=run.id,
            package_version=1,
            status=KnowledgePackageStatus.PUBLISHED,
            source_fingerprint="fp_k_test",
            pipeline_version="1.0.0",
            schema_version="1.0.0",
            validation_status=ValidationStatus.VALID,
        )
        session.add(pkg)

        artifact = ArtifactModel(
            id=uuid.uuid4(),
            artifact_type=ArtifactType.TRANSCRIPT.value,
            content_hash="hash_api_ev",
            storage_uri="s3://bucket/hash_api_ev",
            mime_type="application/json",
            size_bytes=1024,
            schema_version="1.0.0",
            producer_stage="ACQUIRE",
        )
        session.add(artifact)

        ev = EvidenceModel(
            id=uuid.uuid4(),
            video_id=vid.id,
            artifact_id=artifact.id,
            evidence_type=EvidenceType.TRANSCRIPT,
            start_seconds=10.0,
            end_seconds=20.0,
            content="Durable Knowledge Compilers transform videos into structured artifacts.",
            confidence=0.95,
        )
        session.add(ev)

        item = KnowledgeItemModel(
            id=uuid.uuid4(),
            package_id=pkg.id,
            item_type=KnowledgeItemType.CONCEPT,
            title="Knowledge Compiler",
            content={"definition": "Deterministic transformation pipeline"},
            confidence=0.97,
            evidence_ids=[str(ev.id)],
            evidence_support=EvidenceSupport.SUPPORTED,
            validation_status=ValidationStatus.VALID,
        )
        session.add(item)

        rel = KnowledgeRelationshipModel(
            id=uuid.uuid4(),
            package_id=pkg.id,
            source_item_id=item.id,
            target_item_id=item.id,
            relationship_type=RelationshipType.RELATES_TO,
            confidence=0.9,
            metadata_={},
        )
        session.add(rel)

        emb = EmbeddingModel(
            id=uuid.uuid4(),
            knowledge_item_id=item.id,
            embedding_model="text-embedding-3-small",
            embedding_version="1.0.0",
            embedding=[0.05] * 1536,
            search_text="Knowledge Compiler Deterministic transformation pipeline",
        )
        session.add(emb)
        await session.commit()

        pkg_id = str(pkg.id)
        item_id = str(item.id)
        ev_id = str(ev.id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Search knowledge
        s_res = await client.post(
            "/api/v1/knowledge/search",
            json={"query": "Knowledge Compiler", "limit": 5},
        )
        assert s_res.status_code == 200
        assert s_res.json()["total"] >= 1

        # 2. List packages
        pkgs_res = await client.get("/api/v1/knowledge/packages")
        assert pkgs_res.status_code == 200
        assert len(pkgs_res.json()) >= 1

        # 3. Get package detail
        pkg_detail = await client.get(f"/api/v1/knowledge/packages/{pkg_id}")
        assert pkg_detail.status_code == 200
        assert len(pkg_detail.json()["items"]) == 1

        # 4. Get item detail
        item_detail = await client.get(f"/api/v1/knowledge/items/{item_id}")
        assert item_detail.status_code == 200
        assert item_detail.json()["title"] == "Knowledge Compiler"
        assert len(item_detail.json()["evidence"]) == 1

        # 5. List relationships
        rels_res = await client.get(f"/api/v1/knowledge/relationships?package_id={pkg_id}")
        assert rels_res.status_code == 200
        assert len(rels_res.json()) == 1

        # 6. Get evidence detail
        ev_detail = await client.get(f"/api/v1/evidence/{ev_id}")
        assert ev_detail.status_code == 200
        assert "Durable Knowledge Compilers" in ev_detail.json()["content"]


@pytest.mark.asyncio
async def test_reviews_api(session_factory: async_sessionmaker[AsyncSession]):
    """Verify review queue and resolve endpoints."""
    async with session_factory() as session:
        task = ReviewTaskModel(
            id=uuid.uuid4(),
            entity_type="knowledge_package",
            entity_id=uuid.uuid4(),
            reason="Confidence below threshold 0.85",
            status=ReviewTaskStatus.PENDING,
            details={"confidence": 0.82},
        )
        session.add(task)
        await session.commit()
        task_id = str(task.id)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. List reviews
        r_list = await client.get("/api/v1/reviews?status_filter=PENDING")
        assert r_list.status_code == 200
        assert len(r_list.json()) >= 1

        # 2. Get review detail
        r_detail = await client.get(f"/api/v1/reviews/{task_id}")
        assert r_detail.status_code == 200
        assert r_detail.json()["reason"] == "Confidence below threshold 0.85"

        # 3. Resolve review
        resolve_res = await client.post(
            f"/api/v1/reviews/{task_id}/resolve",
            json={
                "decision": "APPROVED",
                "reviewer_id": "operator-1",
                "resolution_notes": "Reviewed and approved by operator",
            },
        )
        assert resolve_res.status_code == 200
        assert resolve_res.json()["status"] == "APPROVED"
        assert resolve_res.json()["reviewer_id"] == "operator-1"
