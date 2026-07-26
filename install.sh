#!/usr/bin/env bash
# =============================================================================
# LILLY AI - installer for Ubuntu 24.04 LTS
#
# Installs system packages, creates a Python 3.12 virtual environment,
# installs Python dependencies, sets up runtime directories, generates a
# local .env file, and (optionally) registers a systemd --user service so
# Lilly can start automatically on login.
# =============================================================================
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${PROJECT_ROOT}/.venv"
PYTHON_BIN="python3.12"

log()  { printf '\033[1;32m[lilly-install]\033[0m %s\n' "$1"; }
warn() { printf '\033[1;33m[lilly-install][WARN]\033[0m %s\n' "$1"; }
die()  { printf '\033[1;31m[lilly-install][ERROR]\033[0m %s\n' "$1"; exit 1; }

require_ubuntu_24() {
  if [[ -r /etc/os-release ]]; then
    . /etc/os-release
    if [[ "${ID:-}" != "ubuntu" || "${VERSION_ID:-}" != "24.04" ]]; then
      warn "This installer targets Ubuntu 24.04 LTS. Detected: ${PRETTY_NAME:-unknown}. Continuing anyway."
    fi
  else
    warn "Could not detect OS release info. Continuing anyway."
  fi
}

install_system_dependencies() {
  log "Installing system packages (sudo required)..."
  sudo apt-get update -y
  sudo apt-get install -y \
    python3.12 python3.12-venv python3.12-dev \
    build-essential cmake pkg-config git curl \
    portaudio19-dev libasound2-dev libpulse-dev \
    ffmpeg tesseract-ocr libzbar0 \
    libgl1 libglib2.0-0 libsm6 libxext6 libxrender1 \
    libboost-all-dev \
    wmctrl xdotool xclip xsel \
    libdbus-1-dev dbus-x11 \
    network-manager bluez \
    pipewire wireplumber pipewire-audio-client-libraries
}

create_virtualenv() {
  if [[ ! -d "${VENV_DIR}" ]]; then
    log "Creating virtual environment at ${VENV_DIR}"
    "${PYTHON_BIN}" -m venv "${VENV_DIR}"
  else
    log "Virtual environment already exists, reusing it."
  fi
}

install_python_dependencies() {
  log "Installing Python dependencies (this can take a while)..."
  # shellcheck disable=SC1091
  source "${VENV_DIR}/bin/activate"
  pip install --upgrade pip setuptools wheel
  pip install -r "${PROJECT_ROOT}/requirements.txt"
  log "Installing Playwright browser binaries for browser automation..."
  playwright install --with-deps chromium || warn "Playwright browser install failed; browser automation will be unavailable until this is resolved."
  deactivate
}

prepare_runtime_directories() {
  log "Preparing runtime directories..."
  mkdir -p "${PROJECT_ROOT}/logs" "${PROJECT_ROOT}/data" "${PROJECT_ROOT}/cache" "${PROJECT_ROOT}/models"
}

prepare_env_file() {
  local env_file="${PROJECT_ROOT}/.env"
  if [[ -f "${env_file}" ]]; then
    log ".env already exists, leaving it untouched."
    return
  fi
  log "Creating .env from .env.example"
  cp "${PROJECT_ROOT}/.env.example" "${env_file}"

  if command -v openssl >/dev/null 2>&1; then
    local jwt_secret
    jwt_secret="$(openssl rand -hex 32)"
    sed -i "s#^LILLY_API__JWT_SECRET=.*#LILLY_API__JWT_SECRET=${jwt_secret}#" "${env_file}"
    log "Generated a random JWT secret for the local API server."
  else
    warn "openssl not found; LILLY_API__JWT_SECRET was left blank. Set it manually in .env before enabling the API."
  fi
}

install_systemd_user_service() {
  read -r -p "Install a systemd --user service to autostart Lilly on login? [y/N] " answer
  case "${answer,,}" in
    y|yes) ;;
    *) log "Skipping systemd service installation."; return ;;
  esac

  local unit_dir="${HOME}/.config/systemd/user"
  local unit_file="${unit_dir}/lilly.service"
  mkdir -p "${unit_dir}"

  cat > "${unit_file}" <<EOF
[Unit]
Description=Lilly AI Assistant
After=graphical-session.target sound.target network-online.target

[Service]
Type=simple
WorkingDirectory=${PROJECT_ROOT}
ExecStart=${VENV_DIR}/bin/python ${PROJECT_ROOT}/launcher.py
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF

  systemctl --user daemon-reload
  systemctl --user enable lilly.service
  log "Installed and enabled systemd --user service 'lilly.service'."
  log "Start it with: systemctl --user start lilly.service"
}

main() {
  require_ubuntu_24
  install_system_dependencies
  create_virtualenv
  install_python_dependencies
  prepare_runtime_directories
  prepare_env_file
  install_systemd_user_service

  log "Installation complete."
  log "Activate the environment with: source ${VENV_DIR}/bin/activate"
  log "Then run: python launcher.py"
}

main "$@"
