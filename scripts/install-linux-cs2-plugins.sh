#!/usr/bin/env bash
# install-linux-cs2-plugins.sh — Metamod + CSS + MatchZy + STK.Bridge into a Linux CS2 tree.
# Analog of scripts/install-local-cs2-plugins.ps1 (Windows DS — do not replace).
#
# Usage:
#   ./scripts/install-linux-cs2-plugins.sh --dry-run
#   CS2_INSTALL_DIR=/opt/cs2 ./scripts/install-linux-cs2-plugins.sh --yes
#
# Does NOT run steamcmd / app_update 730 (CI and verify never download CS2).

set -euo pipefail

DRY_RUN=1
CS2_INSTALL_DIR="${CS2_INSTALL_DIR:-/opt/cs2}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BRIDGE_PROJECT="$ROOT/infra/game-server/plugins/STK.Bridge"
BRIDGE_OUT="$BRIDGE_PROJECT/bin/Release/net8.0"

# Pin to the same majors as install-local-cs2-plugins.ps1
METAMOD_URL="https://mms.alliedmods.net/mmsdrop/2.0/mmsource-2.0.0-git1410-linux.tar.gz"
CSS_URL="https://github.com/roflmuffin/CounterStrikeSharp/releases/download/v1.0.371/counterstrikesharp-with-runtime-linux-1.0.371.zip"
MATCHZY_URL="https://github.com/shobhit-pathak/MatchZy/releases/download/0.8.15/MatchZy-0.8.15.zip"

log() { printf '[linux-cs2-plugins] %s\n' "$*"; }

usage() {
  sed -n '1,16p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    --yes|--execute) DRY_RUN=0; shift ;;
    -h|--help) usage ;;
    *) log "unknown arg: $1"; usage ;;
  esac
done

CSGO_DIR="$CS2_INSTALL_DIR/game/csgo"
ADDONS_DIR="$CSGO_DIR/addons"
BRIDGE_PLUGINS="$ADDONS_DIR/counterstrikesharp/plugins/STK.Bridge"
GAMEINFO="$CSGO_DIR/gameinfo.gi"
TMP_DIR="${TMPDIR:-/tmp}/stk-linux-cs2-plugins"

log "CS2_INSTALL_DIR=$CS2_INSTALL_DIR dry_run=$DRY_RUN"
log "Versions: Metamod git1410 | CSS 1.0.371 linux | MatchZy 0.8.15 | STK.Bridge local"
log "CI does not download CS2 (no steamcmd app_update 730)."
log "  Metamod:  $METAMOD_URL"
log "  CSS:      $CSS_URL"
log "  MatchZy:  $MATCHZY_URL"
log "  dest:     $ADDONS_DIR"

if [[ "$DRY_RUN" -eq 1 ]]; then
  log "DRY-RUN complete — nothing downloaded. Re-run with --yes on the CS2 VPS after app_update 730."
  exit 0
fi

if [[ ! -d "$CSGO_DIR" ]]; then
  log "CS2 tree missing: $CSGO_DIR"
  log "Once on VPS (not in CI): steamcmd +force_install_dir $CS2_INSTALL_DIR +login anonymous +app_update 730 validate +quit"
  exit 1
fi

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || { log "need command: $1"; exit 1; }
}
need_cmd curl
need_cmd tar
need_cmd unzip
need_cmd python3

mkdir -p "$ADDONS_DIR" "$TMP_DIR"

download() {
  local url="$1" dest="$2"
  if [[ -s "$dest" ]]; then
    log "cached: $(basename "$dest")"
    return 0
  fi
  log "download: $url"
  curl -fL --retry 3 -o "$dest" "$url"
}

extract_addons() {
  local archive="$1"
  local stage="$TMP_DIR/extract_$$"
  rm -rf "$stage"
  mkdir -p "$stage"
  case "$archive" in
    *.tar.gz|*.tgz) tar -xzf "$archive" -C "$stage" ;;
    *.zip) unzip -q "$archive" -d "$stage" ;;
    *) log "unknown archive: $archive"; exit 1 ;;
  esac
  local addons
  addons="$(find "$stage" -type d -name addons | head -n 1)"
  if [[ -z "$addons" ]]; then
    log "no addons/ in $(basename "$archive")"
    exit 1
  fi
  cp -a "$addons"/. "$ADDONS_DIR"/
  rm -rf "$stage"
}

download "$METAMOD_URL" "$TMP_DIR/metamod.tar.gz"
extract_addons "$TMP_DIR/metamod.tar.gz"
download "$CSS_URL" "$TMP_DIR/css.zip"
extract_addons "$TMP_DIR/css.zip"
download "$MATCHZY_URL" "$TMP_DIR/matchzy.zip"
extract_addons "$TMP_DIR/matchzy.zip"

if [[ ! -f "$GAMEINFO" ]]; then
  log "missing gameinfo.gi: $GAMEINFO"
  exit 1
fi
if grep -q 'csgo/addons/metamod' "$GAMEINFO"; then
  log "gameinfo.gi already has metamod path"
else
  cp "$GAMEINFO" "$GAMEINFO.bak-stk"
  python3 - "$GAMEINFO" <<'PY'
import pathlib, re, sys
p = pathlib.Path(sys.argv[1])
text = p.read_text(encoding="utf-8", errors="replace")
patched, n = re.subn(
    r"(Game_LowViolence\s+csgo_lv[^\r\n]*)(\r?\n)",
    r"\1\2\t\t\tGame\tcsgo/addons/metamod\n",
    text,
    count=1,
)
if n != 1:
    sys.exit("gameinfo.gi patch failed — add Game csgo/addons/metamod after Game_LowViolence")
p.write_text(patched, encoding="utf-8")
PY
  log "patched gameinfo.gi (backup .bak-stk)"
fi

mkdir -p "$BRIDGE_PLUGINS"
if [[ ! -f "$BRIDGE_OUT/STK.Bridge.dll" ]]; then
  if command -v dotnet >/dev/null 2>&1; then
    log "dotnet build STK.Bridge"
    dotnet build "$BRIDGE_PROJECT/STK.Bridge.csproj" -c Release
  else
    log "STK.Bridge.dll missing and no dotnet SDK. Build on a machine with SDK, then re-run."
    exit 1
  fi
fi
for f in STK.Bridge.dll STK.Bridge.deps.json STK.Bridge.pdb config.json; do
  src="$BRIDGE_OUT/$f"
  if [[ ! -f "$src" ]]; then
    log "missing build artifact: $src"
    exit 1
  fi
  cp -a "$src" "$BRIDGE_PLUGINS/$f"
done
log "STK.Bridge -> $BRIDGE_PLUGINS"
log "INSTALL OK"
log "Next: snapshot the disk, then each match day: ./scripts/cs2-up.sh"
