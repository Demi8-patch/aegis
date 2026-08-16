"""Aegis Background Worker & Reconciler Command."""

import argparse
import asyncio
import os

from aegis_worker.main import WorkerApp


def run_worker(
    worker_id: str | None = None,
    poll_interval: float | None = None,
    reconcile_interval: float | None = None,
) -> None:
    """Launch the Aegis worker and reconciler daemon."""
    app = WorkerApp(
        worker_id=worker_id,
        poll_interval=poll_interval or float(os.getenv("POLL_INTERVAL_SECONDS", "5.0")),
        reconciliation_interval=reconcile_interval
        or float(os.getenv("RECONCILIATION_INTERVAL_SECONDS", "30.0")),
    )
    asyncio.run(app.run())


def main(args: argparse.Namespace) -> None:
    """CLI entrypoint for worker command."""
    run_worker(
        worker_id=getattr(args, "worker_id", None),
        poll_interval=getattr(args, "poll_interval", None),
        reconcile_interval=getattr(args, "reconcile_interval", None),
    )
