#!/usr/bin/env bash
# Install the tiny set of system packages needed by the one-click runner.
#
# Ubuntu 24.04 is the target. The script is idempotent and intentionally
# avoids installing anything that is already present. It never writes or
# prints credentials. Run it directly if a fresh server has no venv/pip:
#
#   ./scripts/bootstrap_system.sh
set -uo pipefail

log() { printf '[bootstrap] %s\n' "$*"; }

if ! command -v apt-get >/dev/null 2>&1; then
  log "apt-get not found; this bootstrap targets Ubuntu/Debian. Install python3, python3-venv, python3-pip and git manually."
  exit 0
fi

if [ "$(id -u)" -eq 0 ]; then
  SUDO=()
elif command -v sudo >/dev/null 2>&1; then
  SUDO=(sudo)
else
  log "Neither root nor sudo is available; install the packages listed below manually."
  log "python3 python3-venv python3-pip git curl ca-certificates build-essential libgomp1"
  exit 1
fi

missing=()
for pkg in python3 python3-venv python3-pip git curl ca-certificates build-essential libgomp1; do
  if ! dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q 'install ok installed'; then
    missing+=("$pkg")
  fi
done

if [ ${#missing[@]} -eq 0 ]; then
  log "system packages already installed"
  exit 0
fi

log "installing system packages: ${missing[*]}"
export DEBIAN_FRONTEND=noninteractive
"${SUDO[@]}" apt-get update -y || { log "apt-get update failed"; exit 1; }
"${SUDO[@]}" apt-get install -y --no-install-recommends "${missing[@]}" || {
  log "apt-get install failed"
  exit 1
}

if ! command -v python3 >/dev/null 2>&1; then
  log "python3 is still unavailable after installation"
  exit 1
fi
log "system bootstrap complete: $(python3 --version 2>&1)"
