"""Unit tests for Aegis CLI commands and argument parser."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from aegis_cli.commands.doctor import run_doctor
from aegis_cli.commands.init import run_init
from aegis_cli.main import create_parser


def test_cli_parser_creation():
    """Verify argument parser configurations and subcommands."""
    parser = create_parser()
    assert parser.prog == "aegis"

    # Test parser with doctor command
    args = parser.parse_args(["doctor"])
    assert args.command == "doctor"

    # Test parser with ingest command
    args = parser.parse_args(["ingest", "https://youtube.com/watch?v=123", "--mock"])
    assert args.command == "ingest"
    assert args.url == "https://youtube.com/watch?v=123"
    assert args.mock is True

    # Test parser with mcp command
    args = parser.parse_args(["mcp", "--port", "8002", "--stdio"])
    assert args.command == "mcp"
    assert args.port == 8002
    assert args.stdio is True

    # Test parser with api command
    args = parser.parse_args(["api", "--port", "8080", "--reload"])
    assert args.command == "api"
    assert args.port == 8080
    assert args.reload is True

    # Test parser with eval command
    args = parser.parse_args(["eval", "--list-cases"])
    assert args.command == "eval"
    assert args.list_cases is True


def test_init_command(tmp_path: Path):
    """Verify environment initialization with secure secret key."""
    env_file = tmp_path / ".env"
    code = run_init(env_file=str(env_file), force=True)
    assert code == 0
    assert env_file.exists()

    content = env_file.read_text()
    assert "SECRET_KEY=" in content
    assert "dev-secret-key-change-in-production" not in content

    # Test without force when file exists
    code_existing = run_init(env_file=str(env_file), force=False)
    assert code_existing == 0


@pytest.mark.asyncio
async def test_doctor_diagnostic():
    """Verify doctor command execution and reporting."""
    with patch.dict(
        os.environ, {"DATABASE_URL": "sqlite+aiosqlite:///:memory:", "STORAGE_BACKEND": "memory"}
    ):
        code = await run_doctor()
        # Returns 0 or 1 depending on whether API key is provided, but should complete cleanly without exceptions
        assert code in (0, 1)
