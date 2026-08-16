#!/usr/bin/env bash
set -euo pipefail

# Aegis Self-Growing Evaluation Loop Runner
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

cd "${REPO_ROOT}"
echo "Executing Aegis Self-Growing Evaluation Loop..."
uv run python infra/scripts/run_eval_loop.py "$@"
