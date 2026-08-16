"""Aegis Initialization Command."""

import secrets
import sys
from pathlib import Path


def run_init(env_file: str = ".env", force: bool = False) -> int:
    """Initialize environment configuration file with secure keys."""
    target_path = Path(env_file).resolve()
    example_path = target_path.parent / ".env.example"

    print("=" * 70)
    print(" Aegis Environment Initializer")
    print("=" * 70)

    if target_path.exists() and not force:
        print(f" [!] Configuration file '{target_path}' already exists.")
        print("     Use --force to overwrite.")
        return 0

    secret_key = secrets.token_hex(32)

    if example_path.exists():
        content = example_path.read_text()
        content = content.replace(
            "SECRET_KEY=dev-secret-key-change-in-production-min-32-chars",
            f"SECRET_KEY={secret_key}",
        )
        target_path.write_text(content)
        print(f" [✓] Created '{target_path}' from .env.example with secure generated SECRET_KEY.")
    else:
        # Fallback template
        default_env = f"""# Aegis Environment Configuration
ENVIRONMENT=development
LOG_LEVEL=INFO
SECRET_KEY={secret_key}

# Database (PostgreSQL 18 + pgvector)
DATABASE_URL=postgresql+asyncpg://aegis_user:aegis_password@localhost:5432/aegis_db
DATABASE_SYNC_URL=postgresql+psycopg://aegis_user:aegis_password@localhost:5432/aegis_db

# Storage (S3 / MinIO)
STORAGE_BACKEND=s3
S3_ENDPOINT_URL=http://localhost:9000
S3_ACCESS_KEY_ID=minioadmin
S3_SECRET_ACCESS_KEY=minioadmin
S3_BUCKET_NAME=aegis-artifacts
S3_REGION_NAME=us-east-1
S3_USE_SSL=false

# Worker / Pipeline
WORKER_ID=worker-node-1
WORKER_LEASE_SECONDS=300
WORKER_HEARTBEAT_SECONDS=15

# LLM Providers (OpenAI)
OPENAI_API_KEY=sk-placeholder
OPENAI_MODEL=gpt-5.6
OPENAI_EMBEDDING_MODEL=text-embedding-3-small

# MCP Server
MCP_HOST=0.0.0.0
MCP_PORT=8001

# API Server
API_HOST=0.0.0.0
API_PORT=8000
"""
        target_path.write_text(default_env)
        print(f" [✓] Created default '{target_path}' with secure generated SECRET_KEY.")

    print("\nNext Steps:")
    print(" 1. Add your OpenAI API key in .env (`OPENAI_API_KEY=sk-...`)")
    print(
        " 2. Start PostgreSQL and MinIO: docker compose -f infra/compose/docker-compose.yml up -d"
    )
    print(" 3. Run migrations: aegis migrate")
    print("=" * 70)
    return 0


def main(args=None) -> None:
    """CLI entrypoint for init."""
    env_file = getattr(args, "env_file", ".env") if args else ".env"
    force = getattr(args, "force", False) if args else False
    sys.exit(run_init(env_file=env_file, force=force))
