"""Aegis Database Migration Command."""

import argparse
import subprocess
import sys
from pathlib import Path


def run_migrate(revision: str = "head", config_path: str | None = None) -> int:
    """Execute Alembic database migrations."""
    print("=" * 70)
    print(" Aegis Database Schema Migration Runner")
    print("=" * 70)

    cfg = config_path or str(Path(__file__).parents[4] / "migrations" / "alembic.ini")
    if not Path(cfg).exists():
        cfg = "migrations/alembic.ini"

    print(f" Applying migrations to '{revision}' using {cfg}...")
    cmd = ["alembic", "-c", cfg, "upgrade", revision]

    try:
        res = subprocess.run(cmd, check=True)
        print(" [✓] Schema migrations applied successfully.")
        return res.returncode
    except subprocess.CalledProcessError as e:
        print(f" [✗] Migration failed with exit code {e.returncode}")
        return e.returncode
    except FileNotFoundError:
        # If alembic binary not in direct path, invoke through python -m alembic
        cmd_py = [sys.executable, "-m", "alembic", "-c", cfg, "upgrade", revision]
        res = subprocess.run(cmd_py)
        return res.returncode


def main(args: argparse.Namespace) -> None:
    """CLI entrypoint for migrate command."""
    code = run_migrate(
        revision=getattr(args, "revision", "head"),
        config_path=getattr(args, "config", None),
    )
    sys.exit(code)
