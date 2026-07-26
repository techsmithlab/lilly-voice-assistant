#!/usr/bin/env bash
# =============================================================================
# LILLY AI - uninstaller
#
# Removes the virtual environment and the systemd --user service. Data,
# logs, cache, and models are preserved unless the user explicitly opts in
# to a full purge.
# =============================================================================
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${PROJECT_ROOT}/.venv"
UNIT_FILE="${HOME}/.config/systemd/user/lilly.service"

log()  { printf '\033[1;32m[lilly-uninstall]\033[0m %s\n' "$1"; }

remove_systemd_service() {
  if [[ -f "${UNIT_FILE}" ]]; then
    log "Stopping and disabling systemd --user service..."
    systemctl --user stop lilly.service 2>/dev/null || true
    systemctl --user disable lilly.service 2>/dev/null || true
    rm -f "${UNIT_FILE}"
    systemctl --user daemon-reload
    log "Removed lilly.service."
  else
    log "No systemd service found, skipping."
  fi
}

remove_virtualenv() {
  if [[ -d "${VENV_DIR}" ]]; then
    log "Removing virtual environment at ${VENV_DIR}"
    rm -rf "${VENV_DIR}"
  else
    log "No virtual environment found, skipping."
  fi
}

purge_user_data() {
  read -r -p "Also delete logs/, data/, cache/, and models/ (conversation history, memory, downloaded models)? [y/N] " answer
  case "${answer,,}" in
    y|yes)
      log "Purging user data directories..."
      rm -rf "${PROJECT_ROOT}/logs" "${PROJECT_ROOT}/data" "${PROJECT_ROOT}/cache" "${PROJECT_ROOT}/models"
      mkdir -p "${PROJECT_ROOT}/logs" "${PROJECT_ROOT}/data" "${PROJECT_ROOT}/cache" "${PROJECT_ROOT}/models"
      log "User data purged."
      ;;
    *)
      log "Keeping user data directories."
      ;;
  esac
}

main() {
  remove_systemd_service
  remove_virtualenv
  purge_user_data
  log "Uninstall complete. Source code and configuration files were left in place."
}

main "$@"
