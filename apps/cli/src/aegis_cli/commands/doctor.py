"""Aegis Doctor / Diagnostic Health Verification Command."""

import asyncio
import os
import shutil
import socket
import sys
from typing import Any

from sqlalchemy import text

from aegis_database.session import create_engine_and_session


def _check_port_in_use(host: str, port: int) -> bool:
    """Check if a local TCP port is already open/listening."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.5)
            result = s.connect_ex((host, port))
            return result == 0
    except Exception:
        return False


async def run_doctor() -> int:
    """Run comprehensive diagnostics on environment, database, storage, and external providers."""
    print("=" * 70)
    print(" Aegis Knowledge Compiler — System Diagnostic & Doctor Probe")
    print("=" * 70)

    checks: list[tuple[str, bool, str]] = []

    # 1. Python Runtime
    py_ver = sys.version_info
    py_str = f"{py_ver.major}.{py_ver.minor}.{py_ver.micro}"
    if py_ver >= (3, 13):
        checks.append(("Python Runtime", True, f"Python {py_str} (>= 3.13 required)"))
    else:
        checks.append(("Python Runtime", False, f"Python {py_str} detected, 3.13+ required"))

    # 2. Package Manager (uv)
    uv_path = shutil.which("uv")
    if uv_path:
        checks.append(("uv Package Manager", True, f"Found at {uv_path}"))
    else:
        checks.append(("uv Package Manager", False, "Not found in PATH (https://astral.sh/uv)"))

    # 3. Media Extraction Tool (yt-dlp)
    try:
        import yt_dlp  # noqa: F401

        checks.append(("yt-dlp Python Module", True, "Installed and ready"))
    except ImportError:
        checks.append(("yt-dlp Python Module", False, "Missing 'yt-dlp' package"))

    # 4. OpenAI API Key
    api_key = os.getenv("OPENAI_API_KEY", "")
    if api_key and not api_key.startswith("sk-placeholder") and len(api_key) > 10:
        checks.append(("OpenAI API Key", True, f"Configured ({api_key[:6]}...{api_key[-4:]})"))
    else:
        checks.append(("OpenAI API Key", False, "OPENAI_API_KEY missing or placeholder"))

    # 5. Database & pgvector Connectivity
    db_url = os.getenv("DATABASE_URL", "")
    if not db_url:
        checks.append(("Database URL", False, "DATABASE_URL environment variable is empty"))
    else:
        try:
            engine, session_factory = create_engine_and_session(db_url)
            async with session_factory() as session:
                res = await session.execute(text("SELECT 1"))
                val = res.scalar()
                if val == 1:
                    checks.append(
                        (
                            "Database Connection",
                            True,
                            f"Connected to {db_url.split('@')[-1] if '@' in db_url else db_url}",
                        )
                    )

                    # Check pgvector if postgresql
                    if "postgres" in db_url:
                        try:
                            v_res = await session.execute(
                                text(
                                    "SELECT extname, extversion FROM pg_extension WHERE extname = 'vector'"
                                )
                            )
                            vec = v_res.fetchone()
                            if vec:
                                checks.append(
                                    ("pgvector Extension", True, f"Active (version {vec[1]})")
                                )
                            else:
                                checks.append(
                                    (
                                        "pgvector Extension",
                                        False,
                                        "pgvector extension not installed in DB ('CREATE EXTENSION vector;')",
                                    )
                                )
                        except Exception as e:
                            checks.append(
                                ("pgvector Extension", False, f"pgvector query failed: {e}")
                            )
                else:
                    checks.append(
                        ("Database Connection", False, "Unexpected response from database")
                    )
            await engine.dispose()
        except Exception as e:
            checks.append(("Database Connection", False, f"Connection failed: {e}"))

    # 6. Object Storage (S3 / MinIO / Memory)
    storage_backend = os.getenv("STORAGE_BACKEND", "s3").lower()
    if storage_backend == "memory":
        checks.append(("Storage Backend", True, "Configured for in-memory storage (Local/Testing)"))
    else:
        s3_endpoint = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
        s3_bucket = os.getenv("S3_BUCKET_NAME", "aegis-artifacts")
        try:
            import aioboto3

            s3_session = aioboto3.Session()
            async with s3_session.client(
                "s3",
                endpoint_url=s3_endpoint,
                aws_access_key_id=os.getenv("S3_ACCESS_KEY_ID", "minioadmin"),
                aws_secret_access_key=os.getenv("S3_SECRET_ACCESS_KEY", "minioadmin"),
                region_name=os.getenv("S3_REGION_NAME", "us-east-1"),
            ) as s3_client:
                await s3_client.head_bucket(Bucket=s3_bucket)
                checks.append(
                    ("S3/MinIO Storage", True, f"Bucket '{s3_bucket}' accessible at {s3_endpoint}")
                )
        except Exception as e:
            checks.append(
                (
                    "S3/MinIO Storage",
                    False,
                    f"Bucket '{s3_bucket}' check failed at {s3_endpoint}: {e}",
                )
            )

    # 7. Ports & Services Check
    api_active = _check_port_in_use("127.0.0.1", 8000)
    checks.append(
        (
            "FastAPI Port (8000)",
            True if api_active else True,
            f"{'Running (:8000)' if api_active else 'Available (not running)'}",
        )
    )

    mcp_active = _check_port_in_use("127.0.0.1", 8001)
    checks.append(
        (
            "MCP Server Port (8001)",
            True if mcp_active else True,
            f"{'Running (:8001)' if mcp_active else 'Available (not running)'}",
        )
    )

    # Summary Display
    passed = sum(1 for _, ok, _ in checks if ok)
    failed = sum(1 for _, ok, _ in checks if not ok)

    for name, ok, details in checks:
        status_tag = "\033[32m[PASS]\033[0m" if ok else "\033[31m[FAIL]\033[0m"
        print(f" {status_tag} {name:<26} : {details}")

    print("-" * 70)
    print(f" Diagnostic Summary: {passed} Passed, {failed} Failed")
    print("=" * 70)

    return 0 if failed == 0 else 1


def main(args: Any = None) -> None:
    """Entrypoint for doctor command."""
    code = asyncio.run(run_doctor())
    sys.exit(code)
