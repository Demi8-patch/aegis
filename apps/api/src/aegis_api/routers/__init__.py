"""Aegis API Routers Package."""

from aegis_api.routers.evidence import router as evidence_router
from aegis_api.routers.knowledge import router as knowledge_router
from aegis_api.routers.playlists import router as playlists_router
from aegis_api.routers.reviews import router as reviews_router
from aegis_api.routers.runs import router as runs_router
from aegis_api.routers.videos import router as videos_router

__all__ = [
    "playlists_router",
    "videos_router",
    "runs_router",
    "knowledge_router",
    "evidence_router",
    "reviews_router",
]
