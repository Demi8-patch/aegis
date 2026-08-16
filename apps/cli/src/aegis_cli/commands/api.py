"""Aegis FastAPI Control REST API Command."""

import argparse
import os

import uvicorn


def run_api(host: str | None = None, port: int | None = None, reload: bool = False) -> None:
    """Launch the FastAPI Control API service."""
    api_host = host or os.getenv("API_HOST", "0.0.0.0")
    api_port = port or int(os.getenv("API_PORT", "8000"))

    print("=" * 70)
    print(" Aegis Control REST API Server")
    print("=" * 70)
    print(f" Listening at : http://{api_host}:{api_port}")
    print(f" Swagger Docs : http://{api_host}:{api_port}/docs")
    print("=" * 70)

    uvicorn.run(
        "aegis_api.main:app",
        host=api_host,
        port=api_port,
        reload=reload,
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
    )


def main(args: argparse.Namespace) -> None:
    """CLI entrypoint for api command."""
    run_api(
        host=getattr(args, "host", None),
        port=getattr(args, "port", None),
        reload=getattr(args, "reload", False),
    )
