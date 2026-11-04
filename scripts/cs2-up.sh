#!/usr/bin/env bash
# cs2-up.sh — start Linux CS2 dedicated from a hoster snapshot (VPS-B).
# Does not install CS2. Does not run steamcmd / app_update 730.
#
# Required env (from .env or the environment): PLATFORM_URL, CS2_WEBHOOK_SECRET, STK_SERVER_ID
# Without any of them: exit ≠ 0, dedicated does not start.
#
# Usage:
#   ./scripts/cs2-up.sh
#   STK_SKIP_DOTENV=1 ./scripts/cs2-up.sh          # tests: do not load .env
#   ./scripts/cs2-up.sh --dry-run                  # still requires the three vars

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DRY_RUN=0

log() { printf '[cs2-up] %s\n' "$*"; }
die() { log "$*"; exit 1; }

usage() {
  sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'
  exit 0
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=1; shift ;;
    -h|--help) usage ;;
    *) die "unknown arg: $1" ;;
  esac
done

load_dotenv() {
  [[ "${STK_SKIP_DOTENV:-}" == "1" ]] && return 0
  local f="${STK_ENV_FILE:-}"
  if [[ -z "$f" && -f "$ROOT/.env" ]]; then
    f="$ROOT/.env"
  fi
  if [[ -z "$f" || ! -f "$f" ]]; then
    return 0
  fi
  local tmp
  tmp="$(mktemp)"
  sed 's/\r$//' "$f" > "$tmp"
  set -a
  # shellcheck disable=SC1090
  source "$tmp"
  set +a
  rm -f "$tmp"
}

blank() {
  local v="${1:-}"
  v="${v//$'\r'/}"
  [[ -z "${v// }" ]]
}

load_dotenv

if blank "${PLATFORM_URL:-}" && [[ -n "${PLATFORM_PUBLIC_URL:-}" ]]; then
  PLATFORM_URL="$PLATFORM_PUBLIC_URL"
fi

missing=0
for n in PLATFORM_URL CS2_WEBHOOK_SECRET STK_SERVER_ID; do
  if blank "${!n:-}"; then
    log "нет $n — dedicated не стартовал"
    missing=1
  fi
done
if [[ "$missing" -ne 0 ]]; then
  log "Задай переменные в .env на VPS-B (не в git). Windows DS: live-cs2-local.ps1, не этот скрипт."
  exit 1
fi

CS2_INSTALL_DIR="${CS2_INSTALL_DIR:-/opt/cs2}"
STK_MATCH_ID="${STK_MATCH_ID:-${STK_MATCH:-m_live}}"
STK_BRIDGE_COMMAND_PORT="${STK_BRIDGE_COMMAND_PORT:-27099}"
STK_BRIDGE_COMMAND_HOST="${STK_BRIDGE_COMMAND_HOST:-0.0.0.0}"
CS2_PORT="${CS2_PORT:-27015}"
CS2_MAP="${CS2_MAP:-de_dust2}"
BIN=""
for cand in \
  "$CS2_INSTALL_DIR/game/bin/linuxsteamrt64/cs2" \
  "$CS2_INSTALL_DIR/game/bin/linuxsteamrt64/cs2.sh"; do
  if [[ -x "$cand" ]]; then
    BIN="$cand"
    break
  fi
done

BRIDGE_DIR="$CS2_INSTALL_DIR/game/csgo/addons/counterstrikesharp/plugins/STK.Bridge"
CFG="$BRIDGE_DIR/config.json"

write_config() {
  if [[ ! -d "$BRIDGE_DIR" ]]; then
    die "нет плагина STK.Bridge ($BRIDGE_DIR). Сначала install-linux-cs2-plugins.sh --yes, затем снимок."
  fi
  if ! command -v python3 >/dev/null 2>&1 && ! command -v python >/dev/null 2>&1; then
    die "нужен python3, чтобы записать config.json без поломки JSON"
  fi
  local py=python3
  command -v python3 >/dev/null 2>&1 || py=python
  PLATFORM_URL="${PLATFORM_URL%/}" \
  CS2_WEBHOOK_SECRET="$CS2_WEBHOOK_SECRET" \
  STK_MATCH_ID="$STK_MATCH_ID" \
  STK_SERVER_ID="$STK_SERVER_ID" \
  STK_BRIDGE_COMMAND_HOST="$STK_BRIDGE_COMMAND_HOST" \
  STK_BRIDGE_COMMAND_PORT="$STK_BRIDGE_COMMAND_PORT" \
  CFG="$CFG" \
  "$py" - <<'PY'
import json, os, pathlib
cfg = {
    "PlatformUrl": os.environ["PLATFORM_URL"],
    "WebhookSecret": os.environ["CS2_WEBHOOK_SECRET"],
    "MatchId": os.environ["STK_MATCH_ID"],
    "ServerId": os.environ["STK_SERVER_ID"],
    "ProtocolVersion": "1",
    "BridgeVersion": "0.3.11",
    "HeartbeatIntervalSeconds": 15,
    "CommandListenHost": os.environ["STK_BRIDGE_COMMAND_HOST"],
    "CommandListenPort": int(os.environ["STK_BRIDGE_COMMAND_PORT"]),
    "EventsPath": "/api/v1/internal/cs2/events",
}
path = pathlib.Path(os.environ["CFG"])
path.write_text(json.dumps(cfg, indent=4) + "\n", encoding="utf-8")
PY
  log "Bridge config.json записан (секреты не печатаем)"
}

if [[ "$DRY_RUN" -eq 1 ]]; then
  log "env OK. dry-run: не стартуем dedicated, не пишем config."
  log "binary would be: ${BIN:-<missing $CS2_INSTALL_DIR/game/bin/linuxsteamrt64/cs2>}"
  log "map=$CS2_MAP port=$CS2_PORT"
  exit 0
fi

write_config

if [[ -z "$BIN" ]]; then
  die "нет бинарника CS2 в $CS2_INSTALL_DIR (скрипт не качает игру; подними VPS из снимка)"
fi

log "start $BIN -dedicated -port $CS2_PORT +map $CS2_MAP"
cd "$CS2_INSTALL_DIR"
exec "$BIN" -dedicated -console -usercon -port "$CS2_PORT" +game_type 0 +game_mode 1 +map "$CS2_MAP"
