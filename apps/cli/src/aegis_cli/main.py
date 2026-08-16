import argparse
import sys

from dotenv import load_dotenv

from aegis_cli import __version__
from aegis_cli.commands import (
    api,
    backup,
    doctor,
    ingest,
    init,
    mcp,
    migrate,
    worker,
)
from aegis_cli.commands import (
    eval as eval_cmd,
)


def create_parser() -> argparse.ArgumentParser:
    """Create top-level argument parser for Aegis CLI."""
    parser = argparse.ArgumentParser(
        prog="aegis",
        description="Aegis — Durable, Evidence-Grounded Knowledge Compiler for AI Agents",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  aegis doctor                                # Diagnose environment, DB, S3, and API keys
  aegis init                                  # Initialize .env with secure SECRET_KEY
  aegis ingest https://youtube.com/playlist.. # Compile video playlist into knowledge
  aegis mcp                                   # Start read-only MCP 2026-07-28 server
  aegis api --port 8000                       # Start FastAPI Control REST API
  aegis worker                                # Start background worker and reconciler
  aegis eval                                  # Run self-growing evaluation benchmark
  aegis migrate                               # Apply latest database migrations
""",
    )

    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"Aegis Knowledge Compiler v{__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # 1. Doctor
    doctor_parser = subparsers.add_parser("doctor", help="Run system diagnostics and health probe")
    doctor_parser.set_defaults(func=doctor.main)

    # 2. Init
    init_parser = subparsers.add_parser("init", help="Initialize environment configuration (.env)")
    init_parser.add_argument("--env-file", default=".env", help="Target env file (default: .env)")
    init_parser.add_argument("--force", "-f", action="store_true", help="Overwrite existing .env")
    init_parser.set_defaults(func=init.main)

    # 3. Ingest
    ingest_parser = subparsers.add_parser("ingest", help="Compile YouTube playlist or video")
    ingest_parser.add_argument("url", help="YouTube playlist or video URL")
    ingest_parser.add_argument("--db-url", help="Database connection URL override")
    ingest_parser.add_argument("--storage", choices=["s3", "memory"], help="Storage backend")
    ingest_parser.add_argument(
        "--mock", action="store_true", help="Run in mock mode (no external API calls)"
    )
    ingest_parser.add_argument("--worker-id", help="Worker identifier")
    ingest_parser.set_defaults(func=ingest.main)

    # 4. MCP
    mcp_parser = subparsers.add_parser("mcp", help="Run read-only MCP 2026-07-28 server")
    mcp_parser.add_argument("--host", default="0.0.0.0", help="MCP server host")
    mcp_parser.add_argument("--port", type=int, default=8001, help="MCP server port")
    mcp_parser.add_argument(
        "--stdio", action="store_true", help="Run in stdio mode for Claude Desktop/Cursor"
    )
    mcp_parser.set_defaults(func=mcp.main)

    # 5. API
    api_parser = subparsers.add_parser("api", help="Run FastAPI Control REST API server")
    api_parser.add_argument("--host", default="0.0.0.0", help="API server host")
    api_parser.add_argument("--port", type=int, default=8000, help="API server port")
    api_parser.add_argument("--reload", action="store_true", help="Enable live code reload")
    api_parser.set_defaults(func=api.main)

    # 6. Worker
    worker_parser = subparsers.add_parser(
        "worker", help="Run background processing worker and reconciler"
    )
    worker_parser.add_argument("--worker-id", help="Worker node identifier")
    worker_parser.add_argument(
        "--poll-interval", type=float, default=5.0, help="Poll interval in seconds"
    )
    worker_parser.add_argument(
        "--reconcile-interval", type=float, default=30.0, help="Reconciliation interval"
    )
    worker_parser.set_defaults(func=worker.main)

    # 7. Eval
    eval_parser = subparsers.add_parser("eval", help="Run continuous evaluation benchmark loop")
    eval_parser.add_argument("--benchmark-file", help="Path to custom eval_benchmarks.json")
    eval_parser.add_argument(
        "--list-cases", action="store_true", help="List registered eval test cases"
    )
    eval_parser.add_argument("--record-failure", help="Record a new regression test query")
    eval_parser.add_argument(
        "--failure-mode",
        default="RETRIEVAL_MISS",
        choices=["RETRIEVAL_MISS", "HALLUCINATION", "CONFIDENCE_DEFECT", "MANUAL_REJECT"],
        help="Regression failure mode",
    )
    eval_parser.add_argument("--notes", help="Notes describing the failure")
    eval_parser.add_argument("--evidence-id", help="Target evidence ID for ground truth binding")
    eval_parser.set_defaults(func=eval_cmd.main)

    # 8. Migrate
    migrate_parser = subparsers.add_parser("migrate", help="Run Alembic schema migrations")
    migrate_parser.add_argument("--revision", default="head", help="Target migration revision")
    migrate_parser.add_argument("--config", help="Path to alembic.ini")
    migrate_parser.set_defaults(func=migrate.main)

    # 9. Backup
    backup_parser = subparsers.add_parser("backup", help="Create database and artifact backup")
    backup_parser.add_argument("--backup-dir", default="./backups", help="Target backup directory")
    backup_parser.set_defaults(func=backup.main, action="backup")

    # 10. Restore
    restore_parser = subparsers.add_parser(
        "restore", help="Restore database and artifacts from backup"
    )
    restore_parser.add_argument("db_file", help="Path to PostgreSQL dump (.sql.gz)")
    restore_parser.add_argument(
        "artifacts_file", nargs="?", help="Path to artifacts archive (.tar.gz)"
    )
    restore_parser.set_defaults(func=backup.main, action="restore")

    return parser


def main() -> None:
    """Main CLI entrypoint."""
    load_dotenv()
    parser = create_parser()

    if len(sys.argv) == 1:
        parser.print_help(sys.stderr)
        sys.exit(0)

    args = parser.parse_args()
    if hasattr(args, "func"):
        args.func(args)
    else:
        parser.print_help(sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
