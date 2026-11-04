#!/usr/bin/env bash
# deploy-cs2.sh — first Linux CS2 image (VPS-B). Not the daily start (that is cs2-up.sh).
# Target: Ubuntu 22.04/24.04. Does NOT run steamcmd app_update 730 (too heavy; not in CI).
#
# Usage:
#   ./scripts/deploy-cs2.sh --dry-run
#   sudo ./scripts/deploy-cs2.sh --yes     # apt + steamcmd binary; then plugins if CS2 tree exists
#
# Daily match: ./scripts/cs2-up.sh  (requires PLATFORM_URL, CS2_WEBHOOK_SECRET, STK_SERVER_ID)

set -euo pipefail

DRY_RUN=1
ASSUME_YES=0
CS2_INSTALL_DIR="${CS2_INSTALL_DIR:-/opt/cs2}"
STEAMCMD_DIR="${STEAMCMD_DIR:-/opt/steamcmd}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALLER="$SCRIPT_DIR/install-linux-cs2-plugins.sh"

log() { printf '[deploy-cs2] %s\n' "$*"; }
run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "DRY-RUN: $*"
  else
    log "+ $*"
    eval "$@"
  fi
}

usage() {
  sed -n '1,16p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --yes|--execute) DRY_RUN=0; ASSUME_YES=1; shift ;;
    -h|--help) usage ;;
    *) log "unknown arg: $1"; usage ;;
  esac
done

if [[ "$DRY_RUN" -eq 0 && "$ASSUME_YES" -ne 1 ]]; then
  log "Refusing to execute without --yes"
  exit 1
fi

log "=== CS2 first-image plan ==="
log "install_dir=$CS2_INSTALL_DIR steamcmd=$STEAMCMD_DIR dry_run=$DRY_RUN"
log "CI / verify never run steamcmd app_update 730."
log ""
log "Cycle: first image (this script + installer) → hoster snapshot → each match day cs2-up.sh"
log "Windows DS stays on live-cs2-local.ps1 / install-local-cs2-plugins.ps1."
log ""

run "mkdir -p '$CS2_INSTALL_DIR' '$STEAMCMD_DIR'"

if [[ "$DRY_RUN" -eq 1 ]]; then
  log "SteamCMD (operator, once, not CI):"
  log "  curl -fsSL https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz | tar -xz -C $STEAMCMD_DIR"
  log "  $STEAMCMD_DIR/steamcmd.sh +force_install_dir $CS2_INSTALL_DIR +login anonymous +app_update 730 validate +quit"
  log ""
  bash "$INSTALLER" --dry-run
  log ""
  log "Then snapshot the disk. Match day: $SCRIPT_DIR/cs2-up.sh"
  log "DRY-RUN complete — no packages installed."
  exit 0
fi

if [[ "$(id -u)" -ne 0 ]]; then
  log "execute mode expects root (sudo)"
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y curl ca-certificates lib32gcc-s1 tar unzip python3

if [[ ! -x "$STEAMCMD_DIR/steamcmd.sh" ]]; then
  mkdir -p "$STEAMCMD_DIR"
  curl -fsSL "https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz" \
    | tar -xz -C "$STEAMCMD_DIR"
fi
log "SteamCMD ready at $STEAMCMD_DIR (app_update 730 is NOT run by this script)"

if [[ -d "$CS2_INSTALL_DIR/game/csgo" ]]; then
  log "CS2 tree found — installing plugins"
  CS2_INSTALL_DIR="$CS2_INSTALL_DIR" bash "$INSTALLER" --yes
  log "First image ready. Snapshot at the hoster, then cs2-up.sh on match days."
  exit 0
fi

log "CS2 tree missing: $CS2_INSTALL_DIR/game/csgo"
log "Once on this VPS (not in CI / not in verify):"
log "  $STEAMCMD_DIR/steamcmd.sh +force_install_dir $CS2_INSTALL_DIR +login anonymous +app_update 730 validate +quit"
log "  CS2_INSTALL_DIR=$CS2_INSTALL_DIR bash $INSTALLER --yes"
log "  snapshot, then $SCRIPT_DIR/cs2-up.sh"
exit 1
