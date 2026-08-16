#!/usr/bin/env bash
set -euo pipefail

# Aegis Healthcheck Helper
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../../.." && pwd)"

cd "${REPO_ROOT}"
echo "Checking Aegis stack health..."
./infra/scripts/healthcheck.sh "$@"
