# infra/game-server — операторский runbook (CS2 VPS)

Контракт: [CONTRACT.md](./CONTRACT.md) · Bridge: [plugins/STK.Bridge/](./plugins/STK.Bridge/) · Fake (без VPS): `tools/fake-cs2/`.

**Локальный CS2 DS @owner (Windows):** [LOCAL-CS2-DS.md](./LOCAL-CS2-DS.md) — `Z:\cs2_dedicated_server\…\Counter-Strike Global Offensive`.

**live deploy на VPS:** только с доступом @owner (SSH). Локально всегда начинай с dry-run.

---

## Быстрый путь без VPS

1. Platform: compose + migrate (TZ001).
2. `tools/fake-cs2` → events/commands.
3. Durable demo stub: Platform пишет в `data/demos/{match_id}/` при `match_completed` (ADR-034).

---

## Установка на Ubuntu VPS

**CI / `verify.ps1` не качают CS2** (`steamcmd app_update 730` в них нет).

Цикл: один раз SteamCMD + плагины → снимок хостера → каждый игровой день `cs2-up.sh` (без секретов dedicated не стартует).

```bash
# план (безопасно, в том числе с ноутбука)
./scripts/deploy-cs2.sh --dry-run
./scripts/install-linux-cs2-plugins.sh --dry-run

# на VPS после app_update 730 (оператор, не CI)
sudo ./scripts/deploy-cs2.sh --yes
# или, если дерево CS2 уже есть:
CS2_INSTALL_DIR=/opt/cs2 ./scripts/install-linux-cs2-plugins.sh --yes

# день матча (нужны PLATFORM_URL, CS2_WEBHOOK_SECRET, STK_SERVER_ID)
./scripts/cs2-up.sh
```

Windows DS владельца **не** этот путь: `install-local-cs2-plugins.ps1` + `live-cs2-local.ps1` — [LOCAL-CS2-DS.md](./LOCAL-CS2-DS.md).

Windows-хелпер (только план): `.\scripts\deploy-cs2.ps1`

### Чеклист

| # | Шаг | Примечание |
|---|-----|------------|
| 1 | SteamCMD + `app_update 730` | CS2 Dedicated |
| 2 | Metamod:Source | актуальный билд под CS2 |
| 3 | CounterStrikeSharp | https://docs.cssharp.dev/ |
| 4 | MatchZy | **не fork** (F1); https://github.com/shobhit-pathak/MatchZy |
| 5 | STK.Bridge | `dotnet build` на машине с SDK → `addons/counterstrikesharp/plugins/STK.Bridge/` |
| 6 | `config.json` Bridge | PlatformUrl, WebhookSecret, MatchId, ServerId, CommandListenPort |
| 7 | Firewall | 27015 game, 27020 GOTV; command port **только** с Platform |
| 8 | Register | `POST /api/v1/game-servers` + `POST /api/v1/matches/{id}/assign-server` |
| 9 | GOTV | `tv_enable 1`, `tv_autorecord 1` |
| 10 | Demo durable | после матча Platform копирует/создаёт запись в `demo_files` → затем можно teardown CS2 |

---

## Register hint

```bash
export PLATFORM_URL=http://<platform-host>:8000
export CS2_WEBHOOK_SECRET=...
export STK_SERVER_ID=srv_1

curl -sS -X POST "$PLATFORM_URL/api/v1/game-servers" \
  -H 'Content-Type: application/json' \
  -d "{\"server_id\":\"$STK_SERVER_ID\",\"endpoint_url\":\"http://<cs2-ip>:27099\",\"webhook_secret\":\"$CS2_WEBHOOK_SECRET\",\"host\":\"<cs2-ip>\",\"port\":27015}"

curl -sS -X POST "$PLATFORM_URL/api/v1/matches/<match_id>/assign-server" \
  -H 'Content-Type: application/json' \
  -d "{\"server_id\":\"$STK_SERVER_ID\"}"
```

### Live локальный DS (без Fake) — TZ009

**Один скрипт (рекомендуется):**

```powershell
cd C:\BestCSTournaments
.\scripts\live-cs2-local.ps1
```

Потом `connect 127.0.0.1:27015` и сыграй раунд.

Ручной путь:

1. Register + `assign-server` (`endpoint_url=http://127.0.0.1:27099`).
2. В Bridge тот же `MatchId` / `ServerId`: правка `config.json` **или** в консоли DS `stk_matchid` / `stk_serverid` без рестарта ([Bridge RCON](./plugins/STK.Bridge/README.md)).
3. Организатор: **Старт на локальном сервере** или `POST …/start-live`.
4. DS шлёт `heartbeat` / `round_*` → счёт на матче.

См. [LOCAL-CS2-DS.md](./LOCAL-CS2-DS.md) · [TZ009-RECON.md](../../workers/developer/notes/TZ009-RECON.md).

---

## Demo lifecycle (ADR-034)

```text
match ends on CS2/Fake
  → ephemeral .dem on game disk (or Fake stub file)
  → Platform finalize → data/demos/{match_id}/*.dem
  → demo_files.durable_uri points to durable path
  → CS2 VPS may be destroyed
```

Запрещено считать демо «сохранённым», пока файл только на ephemeral CS2.

Env: `DEMO_DURABLE_ROOT` (по умолчанию `data/demos` от корня репо / cwd API).

---

## Статус

| Компонент | Состояние |
|-----------|-----------|
| CONTRACT + Fake | working |
| Bridge skeleton | **0.2.0** CSS round events; build net8 |
| deploy-cs2.sh | first-image: steamcmd бинарь + вызов Linux-установщика плагинов (без app_update 730) |
| **Local CS2 DS (@owner)** | Metamod + CSS + MatchZy + STK.Bridge — `scripts/install-local-cs2-plugins.ps1` |
| **Linux CS2 (выезд)** | `install-linux-cs2-plugins.sh` + ежедневный `cs2-up.sh` |
| live start Platform | `POST …/start-live` после assign (Fake `…/start` без регрессии) |
| live_smoke | owner track — рестарт DS + start-live |
