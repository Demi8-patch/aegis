#!/usr/bin/env bash
# ==============================================================================
# Aegis Antigravity Customizations Packager
# Packages Aegis skills, plugin, rules, and MCP configurations into a portable archive.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
DIST_DIR="${REPO_ROOT}/dist"
BUNDLE_NAME="aegis-antigravity-customizations.tar.gz"

mkdir -p "${DIST_DIR}"

echo "Packaging Aegis Antigravity customizations..."
tar -czvf "${DIST_DIR}/${BUNDLE_NAME}" \
  -C "${REPO_ROOT}" \
  .agents/skills/aegis \
  .agents/plugins/aegis \
  .agents/skills.json \
  .agents/plugins.json

echo "========================================================"
echo " Packaging complete!"
echo " Distributable bundle created at: ${DIST_DIR}/${BUNDLE_NAME}"
echo " File size: $(du -h "${DIST_DIR}/${BUNDLE_NAME}" | cut -f1)"
echo "========================================================"
