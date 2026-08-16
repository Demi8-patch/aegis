#!/usr/bin/env bash
# ==============================================================================
# Aegis Knowledge Compiler — Production Installation & Bootstrap Script
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/Demi8-patch/aegis/main/install.sh | bash
#   OR
#   ./install.sh
# ==============================================================================

set -euo pipefail

# ANSI color codes
BOLD="\033[1m"
GREEN="\033[32m"
BLUE="\033[34m"
YELLOW="\033[33m"
RED="\033[31m"
RESET="\033[0m"

log_info() {
    printf "${BLUE}[INFO]${RESET} %s\n" "$1"
}

log_ok() {
    printf "${GREEN}[OK]${RESET} %s\n" "$1"
}

log_warn() {
    printf "${YELLOW}[WARN]${RESET} %s\n" "$1"
}

log_error() {
    printf "${RED}[ERROR]${RESET} %s\n" "$1" >&2
}

print_banner() {
    printf "\n${BOLD}${BLUE}"
    printf "======================================================================\n"
    printf "   AEGIS — Agent-Ready Knowledge Compiler Installer & Bootstrap       \n"
    printf "======================================================================\n"
    printf "${RESET}\n"
}

print_banner

# 1. Detect System Architecture and OS
OS="$(uname -s)"
ARCH="$(uname -m)"
log_info "Detected Platform: ${OS} (${ARCH})"

case "$OS" in
    Linux*)     PLATFORM="linux" ;;
    Darwin*)    PLATFORM="macos" ;;
    *)          PLATFORM="unknown" ;;
esac

if [ "$PLATFORM" = "unknown" ]; then
    log_warn "Untested operating system: ${OS}. Proceeding with standard POSIX setup..."
fi

# 2. Check or Install uv Package Manager
if command -v uv >/dev/null 2>&1; then
    UV_BIN="$(command -v uv)"
    log_ok "Found 'uv' package manager at ${UV_BIN} ($(${UV_BIN} --version))"
else
    log_info "'uv' not found. Installing 'uv' via official Astral installer..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    
    # Export PATH for standard install paths
    export PATH="${HOME}/.local/bin:${HOME}/.cargo/bin:${PATH}"
    if command -v uv >/dev/null 2>&1; then
        log_ok "'uv' successfully installed at $(command -v uv)"
    else
        log_error "Failed to locate 'uv' after installation. Please add ~/.local/bin to your PATH."
        exit 1
    fi
fi

# 3. Locate or Clone Repository
INSTALL_DIR="$(pwd)"
if [ ! -f "${INSTALL_DIR}/pyproject.toml" ] || ! grep -q "aegis" "${INSTALL_DIR}/pyproject.toml" 2>/dev/null; then
    TARGET_DIR="${HOME}/.aegis"
    REPO_URL="${AEGIS_REPO_URL:-https://github.com/Demi8-patch/aegis.git}"
    log_info "Cloning Aegis repository to ${TARGET_DIR}..."

    if [ -d "${TARGET_DIR}" ]; then
        log_info "Updating existing repository at ${TARGET_DIR}..."
        git -C "${TARGET_DIR}" pull --ff-only || true
    else
        git clone "${REPO_URL}" "${TARGET_DIR}"
    fi
    cd "${TARGET_DIR}"
    INSTALL_DIR="${TARGET_DIR}"
fi

log_ok "Working in Aegis directory: ${INSTALL_DIR}"

# 4. Synchronize Python 3.13 Virtual Environment
log_info "Synchronizing Python 3.13 dependencies with uv..."
uv sync

# 5. Initialize Configuration (.env)
if [ ! -f "${INSTALL_DIR}/.env" ]; then
    log_info "Initializing .env configuration with secure generated keys..."
    uv run aegis init
else
    log_ok "Existing .env configuration found."
fi

# 6. Check Docker & Infrastructure Stack
if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    log_ok "Docker and Docker Compose are available."
    if [ "${AUTO_START_DOCKER:-false}" = "true" ]; then
        log_info "Starting PostgreSQL (pgvector) and MinIO storage..."
        docker compose -f infra/compose/docker-compose.yml up -d
        log_info "Applying database migrations..."
        ./infra/scripts/run-migrations.sh || true
    fi
else
    log_warn "Docker Compose not detected. If running without Docker, ensure PostgreSQL 18 (pgvector) and MinIO/S3 are available."
fi

# 7. Run Aegis Diagnostic Health Probe
log_info "Running system diagnostics..."
uv run aegis doctor || true

# 8. Success Output
printf "\n${BOLD}${GREEN}======================================================================${RESET}\n"
printf "${BOLD}${GREEN}   [✓] Aegis Knowledge Compiler successfully installed!               ${RESET}\n"
printf "${BOLD}${GREEN}======================================================================${RESET}\n\n"

printf "${BOLD}Quickstart Commands:${RESET}\n\n"
printf "  ${BOLD}1. Start Infrastructure (PostgreSQL 18 + MinIO):${RESET}\n"
printf "     docker compose -f infra/compose/docker-compose.yml up -d\n\n"
printf "  ${BOLD}2. Run Database Migrations:${RESET}\n"
printf "     uv run aegis migrate\n\n"
printf "  ${BOLD}3. Compile a YouTube Playlist / Video:${RESET}\n"
printf "     uv run aegis ingest \"https://youtube.com/playlist?list=...\"\n\n"
printf "  ${BOLD}4. Launch Read-Only MCP 2026-07-28 Server:${RESET}\n"
printf "     uv run aegis mcp\n\n"
printf "  ${BOLD}5. Launch FastAPI Control REST API:${RESET}\n"
printf "     uv run aegis api --port 8000\n\n"
printf "  ${BOLD}6. Launch Background Worker & Reconciler:${RESET}\n"
printf "     uv run aegis worker\n\n"
printf "  ${BOLD}7. Launch Next.js Operator Web Console:${RESET}\n"
printf "     pnpm install && pnpm --filter aegis-web dev\n\n"
printf "  ${BOLD}8. Run Evaluation Benchmarks:${RESET}\n"
printf "     uv run aegis eval\n\n"
printf "Configuration: Edit ${BOLD}${INSTALL_DIR}/.env${RESET} to supply your OPENAI_API_KEY.\n\n"
