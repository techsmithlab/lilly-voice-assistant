#!/usr/bin/env bash
# =============================================================================
# LILLY AI - updater
#
# Pulls the latest source (if this is a git checkout), refreshes the virtual
# environment's dependencies, and restarts the systemd --user service if it
# is currently active.
# =============================================================================
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${PROJECT_ROOT}/.venv"

log()  { printf '\033[1;32m[lilly-update]\033[0m %s\n' "$1"; }
warn() { printf '\033[1;33m[lilly-update][WARN]\033[0m %s\n' "$1"; }
die()  { printf '\033[1;31m[lilly-update][ERROR]\033[0m %s\n' "$1"; exit 1; }

pull_latest_source() {
  if [[ -d "${PROJECT_ROOT}/.git" ]]; then
    log "Pulling latest changes from git..."
    git -C "${PROJECT_ROOT}" pull --ff-only
  else
    warn "Not a git checkout; skipping source pull. Update the source files manually before re-running this script."
  fi
}

update_python_dependencies() {
  [[ -d "${VENV_DIR}" ]] || die "Virtual environment not found at ${VENV_DIR}. Run ./install.sh first."
  log "Updating Python dependencies..."
  # shellcheck disable=SC1091
  source "${VENV_DIR}/bin/activate"
  pip install --upgrade pip setuptools wheel
  pip install --upgrade -r "${PROJECT_ROOT}/requirements.txt"
  deactivate
}

restart_service_if_active() {
  if systemctl --user is-active --quiet lilly.service 2>/dev/null; then
    log "Restarting active lilly.service..."
    systemctl --user restart lilly.service
  else
    log "lilly.service is not currently active; nothing to restart."
  fi
}

main() {
  pull_latest_source
  update_python_dependencies
  restart_service_if_active
  log "Update complete."
}

main "$@"
