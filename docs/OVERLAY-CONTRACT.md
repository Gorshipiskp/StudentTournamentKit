# Overlay + Production contract (v1)

> Source of truth for Platform ↔ Overlay SPA ↔ Director Agent.  
> Invariants: [INVARIANTS.md](INVARIANTS.md) §3.3 · §7 · §8 · A8 · A12.  
> TZ: [tasks/003_PRODUCTION-SLICE.md](../tasks/003_PRODUCTION-SLICE.md).

**protocol:** `1`  
**Transport:** HTTP GET snapshot · WebSocket full snapshot (no patch in v1).

---

## 1. Overlay snapshot message

Every WS frame and `GET /api/v1/matches/{matchId}/overlay` body:

```json
{
  "protocol": 1,
  "type": "overlay.snapshot",
  "match_id": "m_…",
  "version": 42,
  "data": {
    "scene": "ingame",
    "team_a": { "name": "Team A", "score": 7 },
    "team_b": { "name": "Team B", "score": 5 },
    "map": "de_mirage",
    "round": 12,
    "phase": "live",
    "match_status": "live",
    "paused": false,
    "judge": { "status": "none", "banner": null },
    "watermark": { "text": "STP", "visible": true },
    "tournament_name": "Spring Cup",
    "fx": {
      "kind": "bomb_planted",
      "at": "2026-08-12T20:00:00.000Z",
      "ttl_ms": 45000,
      "seq": 12,
      "label": "Бомба заложена",
      "timer_sec": 40,
      "site": 0
    },
    "player_cards": {
      "team_a": [
        {
          "nickname": "Frost",
          "avatar_url": null,
          "side": "team_a",
          "hp": 100,
          "armor": 100,
          "helmet": true,
          "money": 4300,
          "weapon": "m4a1",
          "nades": ["he", "flash", "smoke"],
          "alive": true
        }
      ],
      "team_b": []
    },
    "branding": {
      "logo_url": "/api/v1/tournaments/{id}/branding/logo",
      "bg_url": null,
      "colors": { "primary": "#d4a84b", "accent": "#efe8da" }
    }
  }
}
```

| Field | Rules |
|-------|--------|
| `version` | Per-match `overlay_revision`, monotonic, DB-backed. Bumps on merge (score/status/scene/override). |
| `type` | Always `overlay.snapshot` (full state). |
| `tournament_name` | Optional. From tournament row; used on intro/teams/break/winner/waiting layouts. |
| `branding` | Optional (TZ005). `logo_url` / `bg_url` are same-origin API paths; watermark always remains. |
| `data.fx` | Optional ephemeral chrome from CS2 (`bomb_*`, `round_win`). Client hides after `ttl_ms` from `at`. On `round_win`, optional `mvp_name` / `mvp_avatar_url` / `mvp_reason` / `mvp_steam_id` — same object, never a second FX that clears the win. |
| `data.auto_mvp` | Default `true`. Director may set `false`; next `round_end` then omits mvp fields. `hide_mvp` strips current mvp chrome only. |
| `data.player_cards` | Optional. `mode`: `hidden` \| `auto` \| `always` (default `auto`). Slots `team_a` / `team_b` after Steam stitch. Auto: strip only in `buy`/`freeze`. Hidden wins. Missing field = hide strip. Empty slots = do not paint five fake zeros. |
| `data.scene` | Layout key from production **desired** scene (director). |
| `data.overlay_delay_seconds` | Optional 0–8. Same number as `desired.overlay_delay_seconds`. Overlay queues snapshots; scene shutter starts after the delayed apply. Missing = 0. |
| `data.team_*`.score | From match game view (Fake/CS2), unless temporary manual override. |
| `data.watermark.visible` | Always `true` — no client flag to hide (F4). |
| `data.judge.banner` | e.g. `tech_pause` / `review_requested` / `null`. |

### Endpoints

| Method | Path | Behavior |
|--------|------|----------|
| `GET` | `/api/v1/matches/{matchId}/overlay` | Current snapshot. **Public** — OBS Browser Source. |
| `WS` | `/ws/overlay/{matchId}` | On connect → full snapshot; on update → full snapshot again. **Public.** |
| `POST` | `/api/v1/matches/{matchId}/overlay/override` | Manual override. Organizer or director invite. |

Reconnect: client discards local state; applies latest snapshot. Patch protocol is out of v1.

### Merge priority (conflict)

```text
judge_banner > manual_overrides (TTL) > game_state (score/round/map)
production.desired.scene → data.scene
```

---

## 2. Production desired / actual

Platform-owned row per match (`production_sessions`). Agent reconciles OBS to **desired**; reports **actual**. Dashboard never talks to OBS (A8).

| Field | Example values |
|-------|----------------|
| `desired.scene` | `waiting` · `intro` · `teams` · `ingame` · `break` · `winner` |
| `actual.scene` | same set, or `null` until Agent reports |
| `desired.stream` | `off` · `on` |
| `desired.overlay_delay_seconds` | `0`…`8` — same as overlay snapshot. Agent waits `delay × 1000 + 280` ms after a new `desired.scene`, then cuts OBS. Changing delay without a new scene does **not** recut. |
| `actual.stream` | `off` · `on` · `unknown` |
| `agent_status` | `disconnected` · `connected` · `degraded` |
| `obs_status` | `disconnected` · `connected` |
| `broadcast_status` | `unknown` · `idle` · `streaming` |

### HTTP (P3+)

| Method | Path | Behavior | Auth |
|--------|------|----------|------|
| `GET` | `/api/v1/matches/{id}/overlay` | current snapshot | **public** (OBS Browser Source) |
| `WS` | `/ws/overlay/{id}` | full snapshot push | **public** (OBS Browser Source) |
| `GET` | `/api/v1/matches/{id}/production` | desired + actual + agent/obs/broadcast | public read (пульт) |
| `PATCH` | `/api/v1/matches/{id}/production` | update `desired.scene` / stream flags | organizer **or** director invite (`director.control`) |
| `POST` | `/api/v1/matches/{id}/overlay/override` | manual score/names/delay | same as PATCH production |
| `POST` | `/api/v1/matches/{id}/overlay/fx` | lab / smoke FX | same as PATCH production |

Сдвиг оверлея задаётся override оверлея (пульт «Задержка оверлея»), не этим PATCH. GET и `production.desired` копируют то же число.

### Agent session WS (P3+)

| Method | Path | Auth |
|--------|------|------|
| `WS` | `/ws/agent/{matchId}?token=` | `STK_AGENT_TOKEN` (or header `X-STK-Agent-Token`) |

Agent sends `agent.ping` every 20s; Platform replies `agent.pong`. Read idle on the agent is 90s.

On connect → push current `production.desired`. On PATCH desired → outbox → hub push.  
On reconnect: apply **desired**, do not replay command history (A12).

---

## 3. Agent ↔ Platform WS (minimum message types)

Channel (P3–P4): Agent session WS (auth stub token/env). Not the overlay Browser Source socket.

| `type` | Direction | Purpose |
|--------|-----------|---------|
| `agent.hello` | Agent → Platform | session start; protocol/version |
| `production.desired` | Platform → Agent | full desired push (scene, stream, overlay_delay_seconds) |
| `production.actual` | Agent → Platform | observed OBS scene/stream/status |
| `agent.ping` / `agent.pong` | both | liveness (optional) |

Imperative one-shots (later): `obs.refresh_browser_source` — not SoT; desired remains authoritative.

---

## 4. Outbox side effects

| `event_type` | After | Handler |
|--------------|-------|---------|
| `overlay.updated` | overlay revision persisted | in-memory WS hub broadcast (`notify_overlay`) |
| `production.desired_changed` | PATCH desired (P3) | notify Agent channel |

Business transition is durable in MySQL **before** WS fanout (A2, F5).
