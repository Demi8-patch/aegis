#!/usr/bin/env bash
# ==============================================================================
# Aegis Antigravity Customizations Installer
# Installs Aegis skill, plugin, rules, and MCP server configuration
# for Antigravity (global CLI/IDE or project workspace).
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

INSTALL_MODE="global"
TARGET_DIR=""

show_help() {
  cat <<EOF
Usage: ./infra/scripts/install_antigravity_customizations.sh [OPTIONS]

Options:
  --global             Install customizations globally for current user (default)
                       Target skills: ~/.gemini/antigravity-cli/skills/aegis
                       Target plugin: ~/.gemini/config/plugins/aegis
  --workspace <DIR>    Install/link customizations into a specific workspace repository (.agents/)
  -h, --help           Show this help message

Examples:
  ./infra/scripts/install_antigravity_customizations.sh --global
  ./infra/scripts/install_antigravity_customizations.sh --workspace /path/to/another/repo
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --global)
      INSTALL_MODE="global"
      shift
      ;;
    --workspace)
      INSTALL_MODE="workspace"
      TARGET_DIR="${2:-}"
      if [[ -z "${TARGET_DIR}" ]]; then
        echo "Error: --workspace requires a directory argument" >&2
        exit 1
      fi
      shift 2
      ;;
    -h|--help)
      show_help
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      show_help
      exit 1
      ;;
  esac
done

echo "========================================================"
echo " Aegis Antigravity Customization Installer"
echo " Mode: ${INSTALL_MODE}"
echo "========================================================"

SOURCE_SKILL_DIR="${REPO_ROOT}/.agents/skills/aegis"
SOURCE_PLUGIN_DIR="${REPO_ROOT}/.agents/plugins/aegis"

if [[ ! -d "${SOURCE_SKILL_DIR}" ]]; then
  echo "Error: Skill source not found at ${SOURCE_SKILL_DIR}" >&2
  exit 1
fi

if [[ "${INSTALL_MODE}" == "global" ]]; then
  GLOBAL_SKILLS_ROOT="${HOME}/.gemini/antigravity-cli/skills"
  GLOBAL_PLUGINS_ROOT="${HOME}/.gemini/config/plugins"
  GLOBAL_MANIFEST="${GLOBAL_SKILLS_ROOT}/.antigravity-install-manifest.json"

  mkdir -p "${GLOBAL_SKILLS_ROOT}/aegis" "${GLOBAL_PLUGINS_ROOT}/aegis"

  echo "Installing skill to ${GLOBAL_SKILLS_ROOT}/aegis..."
  cp -r "${SOURCE_SKILL_DIR}/"* "${GLOBAL_SKILLS_ROOT}/aegis/"

  echo "Installing plugin to ${GLOBAL_PLUGINS_ROOT}/aegis..."
  cp -r "${SOURCE_PLUGIN_DIR}/"* "${GLOBAL_PLUGINS_ROOT}/aegis/"

  # Update install manifest if exists
  if [[ -f "${GLOBAL_MANIFEST}" ]]; then
    python3 -c "
import json
try:
    with open('${GLOBAL_MANIFEST}', 'r') as f:
        data = json.load(f)
    entries = set(data.get('entries', []))
    entries.add('aegis')
    data['entries'] = sorted(list(entries))
    with open('${GLOBAL_MANIFEST}', 'w') as f:
        json.dump(data, f, indent=2)
    print('Updated install manifest successfully.')
except Exception as e:
    print(f'Warning: Could not update manifest: {e}')
"
  fi

  echo "Global installation complete! Aegis skill and plugin are now available across all Antigravity sessions."

elif [[ "${INSTALL_MODE}" == "workspace" ]]; then
  WORKSPACE_AGENTS="${TARGET_DIR}/.agents"
  mkdir -p "${WORKSPACE_AGENTS}/skills/aegis" "${WORKSPACE_AGENTS}/plugins/aegis"

  echo "Installing skill to ${WORKSPACE_AGENTS}/skills/aegis..."
  cp -r "${SOURCE_SKILL_DIR}/"* "${WORKSPACE_AGENTS}/skills/aegis/"

  echo "Installing plugin to ${WORKSPACE_AGENTS}/plugins/aegis..."
  cp -r "${SOURCE_PLUGIN_DIR}/"* "${WORKSPACE_AGENTS}/plugins/aegis/"

  # Copy skills.json and plugins.json if not present
  if [[ ! -f "${WORKSPACE_AGENTS}/skills.json" ]]; then
    cp "${REPO_ROOT}/.agents/skills.json" "${WORKSPACE_AGENTS}/skills.json"
  fi
  if [[ ! -f "${WORKSPACE_AGENTS}/plugins.json" ]]; then
    cp "${REPO_ROOT}/.agents/plugins.json" "${WORKSPACE_AGENTS}/plugins.json"
  fi

  echo "Workspace installation complete for ${TARGET_DIR}!"
fi
