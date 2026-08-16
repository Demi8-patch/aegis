"""Aegis Backup and Restore Command."""

import argparse
import os
import subprocess
import sys
from pathlib import Path


def run_backup(backup_dir: str = "./backups") -> int:
    """Trigger PostgreSQL and S3 artifact backup."""
    script = Path(__file__).parents[4] / "infra" / "scripts" / "backup.sh"
    if not script.exists():
        script = Path("infra/scripts/backup.sh")

    if not script.exists():
        print(f" [✗] Backup script not found at {script}")
        return 1

    env = os.environ.copy()
    env["BACKUP_DIR"] = backup_dir
    res = subprocess.run(["bash", str(script)], env=env)
    return res.returncode


def run_restore(db_file: str, artifacts_file: str | None = None) -> int:
    """Trigger PostgreSQL and S3 artifact restore."""
    script = Path(__file__).parents[4] / "infra" / "scripts" / "restore.sh"
    if not script.exists():
        script = Path("infra/scripts/restore.sh")

    if not script.exists():
        print(f" [✗] Restore script not found at {script}")
        return 1

    cmd = ["bash", str(script), db_file]
    if artifacts_file:
        cmd.append(artifacts_file)
    res = subprocess.run(cmd)
    return res.returncode


def main(args: argparse.Namespace) -> None:
    """CLI entrypoint for backup/restore command."""
    if getattr(args, "action", "backup") == "restore":
        code = run_restore(args.db_file, getattr(args, "artifacts_file", None))
    else:
        code = run_backup(getattr(args, "backup_dir", "./backups"))
    sys.exit(code)
