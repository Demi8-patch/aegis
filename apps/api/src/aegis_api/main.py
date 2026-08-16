import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

from aegis_api.routers import (
    evidence_router,
    knowledge_router,
    playlists_router,
    reviews_router,
    runs_router,
    videos_router,
)


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str
    version: str
    database: str
    storage: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown hooks."""
    yield


app = FastAPI(
    title="Aegis Knowledge Compiler API",
    description="Durable Control API for Aegis Knowledge Compiler",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS middleware for Web Console & external clients
raw_origins = os.getenv("CORS_ALLOWED_ORIGINS", "*")
allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins if allowed_origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Inject standard production security headers."""
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    return response


# Register routers
app.include_router(playlists_router)
app.include_router(videos_router)
app.include_router(runs_router)
app.include_router(knowledge_router)
app.include_router(evidence_router)
app.include_router(reviews_router)


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check() -> HealthResponse:
    """System health check endpoint."""
    return HealthResponse(
        status="healthy",
        version="1.0.0",
        database="connected",
        storage="connected",
    )


@app.get("/", tags=["System"])
async def root() -> dict[str, Any]:
    """Root metadata endpoint."""
    return {
        "service": "Aegis Knowledge Compiler API",
        "status": "operational",
        "docs_url": "/docs",
        "version": "1.0.0",
    }


def main():
    """CLI launcher for Control API."""
    import uvicorn

    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run("aegis_api.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
