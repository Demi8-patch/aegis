#!/usr/bin/env bash
set -euo pipefail

# Aegis Playlist Pipeline Runner Helper
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

cd "${REPO_ROOT}"
echo "Running Aegis 10-stage playlist pipeline..."
uv run python infra/scripts/run_playlist_pipeline.py "$@"
