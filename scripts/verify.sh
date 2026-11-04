#!/usr/bin/env bash
# STK verify — twin of verify.ps1 (TZ010 Production Ready; Fake CI — live OBS/CS2/WHIP not required)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "== STK verify (TZ010 Production Ready - Fake CI; live OBS/CS2/WHIP not required) =="
echo "root: $ROOT"

venv_python() {
  local dir="$1"
  if [[ -x "$dir/.venv/Scripts/python.exe" ]]; then
    echo "$dir/.venv/Scripts/python.exe"
  elif [[ -x "$dir/.venv/bin/python" ]]; then
    echo "$dir/.venv/bin/python"
  else
    echo ""
  fi
}

host_python() {
  if command -v python3 >/dev/null 2>&1; then
    command -v python3
  elif command -v python >/dev/null 2>&1; then
    command -v python
  else
    echo ""
  fi
}

ensure_venv() {
  local dir="$1"
  local py
  py="$(venv_python "$dir")"
  if [[ -n "$py" ]]; then
    echo "$py"
    return 0
  fi
  local hp
  hp="$(host_python)"
  [[ -n "$hp" ]] || { echo "python not found" >&2; exit 1; }
  echo "Creating $dir/.venv ..." >&2
  (cd "$dir" && "$hp" -m venv .venv)
  py="$(venv_python "$dir")"
  [[ -n "$py" ]] || { echo "venv python missing in $dir" >&2; exit 1; }
  (cd "$dir" && "$py" -m pip install -e ".[dev]") >&2
  echo "$py"
}

if [[ ! -f .env ]]; then
  if [[ -f .env.example ]]; then
    echo "No .env - copying .env.example (dev placeholders)"
    cp .env.example .env
  else
    echo "Missing .env / .env.example" >&2
    exit 1
  fi
fi

echo
echo "[1/7] artifacts (TZ010 Production Ready + prior)"
required=(
  docs/PRODUCTION-RUNBOOK.md
  docs/PRODUCTION-RECOVERY.md
  docs/UPDATE.md
  docs/TOURNAMENT-BROADCAST.md
  workers/developer/notes/TZ010-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ010-OWNER-SMOKE.md
  workers/developer/notes/TZ010-RECON.md
  tasks/010_PRODUCTION-READY.md
  infra/game-server/CONTRACT.md
  infra/game-server/LOCAL-CS2-DS.md
  scripts/live-cs2-local.ps1
  scripts/install-local-cs2-plugins.ps1
  scripts/cs2-up.sh
  scripts/install-linux-cs2-plugins.sh
  scripts/deploy-cs2.sh
  tools/fake-cs2/fake_cs2/cli.py
  infra/game-server/plugins/STK.Bridge/STK.Bridge.csproj
  infra/game-server/plugins/STK.Bridge/GameScoreReader.cs
  infra/platform/docker-compose.yml
  infra/platform/docker-compose.broadcast.yml
  infra/mediamtx/mediamtx.yml
  infra/mediamtx/README.md
  infra/mediamtx/spike/whep.html
  docs/OVERLAY-CONTRACT.md
  docs/WEBRTC-CONTRACT.md
  docs/BROADCAST-DELAY.md
  docs/BROADCAST-HEALTH.md
  docs/ALPHA-RUNBOOK.md
  docs/ALPHA-LIVE-TRACKS.md
  docs/alpha/organizer.md
  docs/alpha/director.md
  docs/alpha/judge.md
  docs/alpha/POST-MORTEM-TEMPLATE.md
  scripts/alpha-dry-run.ps1
  apps/director-agent/templates/scenes.json
  apps/director-agent/templates/README.md
  apps/director-agent/internal/infrastructure/webrtc/live_track.go
  apps/director-agent/internal/infrastructure/webrtc/fake_track.go
  apps/director-agent/internal/infrastructure/webrtc/README.md
  apps/overlay/src/lib/scenes/WaitingScene.svelte
  apps/overlay/src/lib/scenes/WinnerScene.svelte
  apps/overlay/src/lib/whepClient.ts
  apps/overlay/src/lib/WatchPage.svelte
  apps/dashboard/src/lib/DirectorPage.svelte
  apps/dashboard/src/lib/MatchOps.svelte
  apps/dashboard/src/lib/AdminDiagnosticsPage.svelte
  apps/api/app/application/commands/get_match_health.py
  apps/api/app/application/commands/get_platform_diagnostics.py
  apps/api/app/application/commands/write_audit.py
  apps/api/app/application/commands/start_match.py
  apps/api/app/presentation/http/routers/whip.py
  apps/api/app/presentation/http/routers/admin_diagnostics.py
  apps/api/app/infrastructure/security/mediamtx_credentials.py
  apps/api/tests/test_match_health_unit.py
  apps/api/tests/test_audit_unit.py
  apps/api/tests/test_match_ops_unit.py
  apps/api/tests/test_mediamtx_credentials_unit.py
  apps/api/tests/test_admin_diagnostics_unit.py
  apps/api/tests/test_failures_a_e.py
  workers/developer/notes/TZ006-OWNER-SMOKE.md
  workers/developer/notes/TZ007-OWNER-SMOKE.md
  workers/developer/notes/TZ007-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ008-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ008-OWNER-SMOKE.md
  workers/developer/notes/TZ009-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ009-OWNER-SMOKE.md
  workers/developer/notes/TZ009-RECON.md
  workers/developer/notes/TZ011-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ011-OWNER-SMOKE.md
  workers/developer/notes/TZ011-SPIKE.md
  workers/developer/notes/TZ013-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ013-OWNER-SMOKE.md
  workers/developer/notes/TZ014-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ014-OWNER-SMOKE.md
  workers/developer/notes/TZ015-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ015-OWNER-SMOKE.md
  workers/developer/notes/TZ016-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ016-OWNER-SMOKE.md
  workers/developer/notes/TZ017-PROMPT-RUNBOOK.md
  workers/developer/notes/TZ017-OWNER-SMOKE.md
  tasks/008_LIVE-WEBRTC.md
  tasks/009_LIVE-CS2-LOCAL.md
  tasks/011_OBS-WHIP.md
  tasks/013_PLAYER-IDENTITY.md
  tasks/014_SERVER-ALLOWLIST.md
  tasks/015_PLAYER-HUD.md
  tasks/016_REMOTE-BROADCAST.md
  tasks/017_SCENE-TRANSITIONS.md
  apps/overlay/src/lib/sceneTransition.ts
  apps/overlay/src/lib/scenes/SceneShutter.svelte
  apps/api/alembic/versions/0012_tournament_branding.py
  apps/api/alembic/versions/0013_match_audit_log.py
  apps/api/alembic/versions/0014_player_avatar.py
  apps/api/alembic/versions/0015_player_steam_avatar.py
  apps/api/alembic/versions/0016_match_allowlist_extra.py
  apps/api/alembic/versions/0017_match_allowlist_status.py
  apps/api/alembic/versions/0018_match_live_players.py
)
for f in "${required[@]}"; do
  [[ -f "$f" ]] || { echo "missing required artifact: $f" >&2; exit 1; }
done
echo "OK artifacts"

echo
echo "TZ017 F7: no OBS stinger file in templates (Fake / no live OBS)"
stingers=$(find apps/director-agent/templates -type f \( -name '*.webm' -o -name '*.mov' -o -name '*.mkv' \) 2>/dev/null || true)
if [[ -n "$stingers" ]]; then
  echo "F7: stinger must not be in git: $stingers" >&2
  exit 1
fi
echo "OK TZ017 no stinger in templates"

echo
echo "[2/7] docker compose config (webrtc and whip profiles)"
compose=infra/platform/docker-compose.yml
broadcast=infra/platform/docker-compose.broadcast.yml
docker compose --env-file .env -f "$compose" config --quiet
docker compose --env-file .env -f "$compose" --profile webrtc config --quiet
docker compose --env-file .env -f "$compose" --profile whip config --quiet
echo "OK compose config (coturn + mediamtx profiles; containers need not be up)"
docker compose --env-file .env -f "$compose" -f "$broadcast" config --quiet
echo "OK compose broadcast overlay config (no container up)"

if ! grep -Eq '^srt:[[:space:]]*yes[[:space:]]*$' infra/mediamtx/mediamtx.yml; then
  echo "infra/mediamtx/mediamtx.yml: expected srt: yes" >&2
  exit 1
fi
if ! grep -Fq '~^cs2/.+$' infra/mediamtx/mediamtx.yml; then
  echo "infra/mediamtx/mediamtx.yml: expected path ~^cs2/.+$" >&2
  exit 1
fi
echo "OK mediamtx.yml srt + cs2/ (live SRT not required)"

bash -n scripts/cs2-up.sh
bash -n scripts/install-linux-cs2-plugins.sh
bash -n scripts/deploy-cs2.sh
export STK_SKIP_DOTENV=1
unset PLATFORM_URL CS2_WEBHOOK_SECRET STK_SERVER_ID || true
set +e
bash scripts/cs2-up.sh
cs2_rc=$?
set -e
if [[ "$cs2_rc" -eq 0 ]]; then
  echo "cs2-up.sh must fail without PLATFORM_URL / CS2_WEBHOOK_SECRET / STK_SERVER_ID" >&2
  exit 1
fi
echo "OK cs2-up.sh refuses missing secrets"
bash scripts/install-linux-cs2-plugins.sh --dry-run
bash scripts/deploy-cs2.sh --dry-run
echo "OK linux plugin dry-run (CI does not download CS2)"
unset STK_SKIP_DOTENV

echo
echo "[3/7] pytest apps/api"
api_py="$(ensure_venv apps/api)"
export MYSQL_HOST="${MYSQL_HOST:-127.0.0.1}"
export MYSQL_PORT="${MYSQL_PORT:-3307}"
export MYSQL_USER="${MYSQL_USER:-stk}"
export MYSQL_PASSWORD="${MYSQL_PASSWORD:-changeme_stk_dev}"
export MYSQL_DATABASE="${MYSQL_DATABASE:-stk}"
export MYSQL_SSL=""
export STK_SESSION_SECRET="${STK_SESSION_SECRET:-dev_session_secret_change_me}"
export STK_AGENT_TOKEN="${STK_AGENT_TOKEN:-dev_agent_token_change_me}"
export TURN_SECRET="${TURN_SECRET:-dev_turn_secret_change_me}"
export STK_ORGANIZER_USERNAME="${STK_ORGANIZER_USERNAME:-organizer}"
export STK_ORGANIZER_PASSWORD="${STK_ORGANIZER_PASSWORD:-changeme_organizer}"
(cd apps/api && "$api_py" -m pytest -q)
echo "OK pytest"

echo
echo "[4/7] fake-cs2 self-test"
fake_py="$(ensure_venv tools/fake-cs2)"
(cd tools/fake-cs2 && "$fake_py" -m fake_cs2 self-test && "$fake_py" -m pytest -q)
echo "OK fake-cs2"

echo
echo "[5/7] overlay + dashboard + judge build"
npm_build_strict() {
  local dir="$1"
  cd "$ROOT/$dir"
  if [[ ! -d node_modules ]]; then
    echo "npm install ($dir)..."
    npm install --no-fund
  fi
  npm run build
  if node -e "const p=require('./package.json'); process.exit(p.scripts&&p.scripts.test?0:1)"; then
    npm test
  fi
  cd "$ROOT"
}
npm_build_strict apps/overlay
npm_build_strict apps/dashboard
npm_build_strict apps/judge
echo "OK frontend builds"

echo
echo "[6/7] director-agent go test (+ fake-webrtc + live_track unit, no OBS)"
command -v go >/dev/null || { echo "go not found in PATH (install Go 1.22+ for Agent GATE)" >&2; exit 1; }
agent_out=stk-director-agent
case "${OSTYPE:-}" in
  msys*|cygwin*|win32*) agent_out=stk-director-agent.exe ;;
esac
(cd apps/director-agent && go test ./... && go build -o "$agent_out" ./cmd/agent)
echo "OK director-agent"

echo
echo "[7/7] alembic artifacts (0018 live players + prior)"
[[ -f apps/api/alembic/versions/0018_match_live_players.py ]] || { echo "missing alembic 0018_match_live_players" >&2; exit 1; }
[[ -f apps/api/alembic/versions/0012_tournament_branding.py ]] || { echo "missing alembic 0012_tournament_branding" >&2; exit 1; }
echo "OK migrations artifact"

echo
echo "VERIFY OK - TZ010 Production Ready (Fake CI; live OBS/CS2/WHIP not required)"
echo "TZ017 scene transitions = gate_ready; @owner: TZ017-OWNER-SMOKE.md -> done"
echo "TZ016 remote broadcast = gate_ready; @owner: TZ016-OWNER-SMOKE.md -> done"
echo "TZ015 player HUD = gate_ready; @owner: TZ015-OWNER-SMOKE.md -> done"
echo "TZ014 server allowlist = gate_ready; @owner: TZ014-OWNER-SMOKE.md -> done"
echo "TZ013 player identity = gate_ready; @owner: TZ013-OWNER-SMOKE.md -> done"
echo "production_ready = gate_ready; @owner: TZ010-OWNER-SMOKE.md -> production_ready=done"
echo "Also open: TZ011 live_whip / TZ009 live_cs2_local; TL: Twitch or BestTvGU"
exit 0
