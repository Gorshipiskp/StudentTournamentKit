# scripts/

Скрипты локальной разработки и проверок StudentTournamentKit.

**Запуск по ролям (обёртки и памятки):** [docs/launch/README.md](../docs/launch/README.md) · папка `docs/launch/run/`.

Операторский день матча: [`docs/PRODUCTION-RUNBOOK.md`](../docs/PRODUCTION-RUNBOOK.md).  
После `git pull` (migrate, profiles): [`docs/UPDATE.md`](../docs/UPDATE.md).

| Скрипт | Назначение |
|--------|------------|
| **`dev-desk.ps1`** | **Dev Desk** (TZ012): UI :5199 + при необходимости Desk API :7199 — [apps/dev-desk/README.md](../apps/dev-desk/README.md) |
| **`dev-desk-api.ps1`** | Только **Dev Desk API** на `127.0.0.1:7199` (оркестратор процессов) |
| **`live-cs2-local.ps1`** | **Один клик Live CS2:** .env → API → overlay/judge/agent → матч → start-live → Bridge (+ DS) |
| **`dev-remote.ps1`** | **Dev (remote MySQL):** API + overlay + dashboard + judge + agent + MediaMTX |
| **`dev-remote.sh`** | Облегчённый bash: API + overlay + dashboard (без judge / agent / MediaMTX) |
| **`alpha-dry-run.ps1`** | **Alpha Fake E2E:** preconditions + `verify.ps1` + human checklist |
| `verify.ps1` | GATE: pytest, сборки, fake-cs2, go test |
| `verify.sh` | Тот же GATE для bash / WSL (на Windows канон — `verify.ps1`) |
| `cs2-up.sh` | **VPS-B день матча:** отказ без секретов, старт dedicated |
| `install-linux-cs2-plugins.sh` | **Linux DS:** Metamod + CSS + MatchZy + Bridge (`--dry-run` в CI) |
| `deploy-cs2.sh` | Первый Linux-образ: steamcmd-бинарь + вызов установщика; **не** `app_update 730` |
| `deploy-cs2.ps1` | Windows-хелпер для deploy-cs2 |
| **`install-local-cs2-plugins.ps1`** | **@owner Windows DS:** Metamod + CSS + MatchZy + STK.Bridge |

Операторский runbook CS2: [`infra/game-server/README.md`](../infra/game-server/README.md).  
Локальный CS2 DS @owner: [`infra/game-server/LOCAL-CS2-DS.md`](../infra/game-server/LOCAL-CS2-DS.md).  
**Live матч одной командой:** [`live-cs2-local.ps1`](live-cs2-local.ps1).  
Live SSH-деплой на VPS — только @owner.

---

## Dev Desk — панель локальных запусков (TZ012)

```powershell
cd C:\BestCSTournaments
.\scripts\dev-desk.ps1
```

UI http://127.0.0.1:5199 · API оркестратора http://127.0.0.1:7199 (только localhost).  
Поднимает стек (API/фронты/MediaMTX), контекст match ID и ссылки.  
Smoke: [`workers/developer/notes/TZ012-OWNER-SMOKE.md`](../workers/developer/notes/TZ012-OWNER-SMOKE.md).  
`verify.ps1` Desk не трогает.

---

## live-cs2-local — Live CS2 без ручной возни

```powershell
cd C:\BestCSTournaments
.\scripts\live-cs2-local.ps1
```

Поднимает API (с корневым `.env`), dashboard, **overlay/watch**, **judge**, **director-agent**, создаёт матч `m_live_cs2`, регистрирует `srv_local`, assign + **start-live**, staff-links, пишет Bridge `config.json` на DS.  
Дальше: `connect 127.0.0.1:27015` → раунд. Соло с ботами ок. В конце скрипт печатает ссылки судьи и комментатора.

Реальный OBS + **сцены** по умолчанию (видео комментаторам = **OBS WHIP**, не `--live-webrtc`). В `.env` **раскомментируй** и задай:
`STK_OBS_URL=ws://127.0.0.1:4455` и `STK_OBS_PASSWORD=...`.  
Без пароля скрипт **не** уходит в silent fake — ошибка (или явный `-AllowFakeAgent` → fake-webrtc + `/watch?media=fake`).  
После старта скрипт печатает шаги WHIP (`whip-publish` → OBS → `/watch`).

Флаги: `-MatchId`, `-ServerId`, `-SkipDashboard`, `-SkipOverlay`, `-SkipJudge`, `-SkipAgent`, `-SkipDsStart`, `-AllowFakeAgent`, `-ObsPassword`, `-AllowLocalDb`, `-SkipMigrate`.

---

## dev-remote — dev-стек с удалённой БД

**Когда использовать:** рабочая MySQL в облаке (Timeweb `*.twc1.net`), разработка на ноутбуке с OBS/overlay/dashboard.  
**Когда не использовать:** офлайн без облака → локальный Compose MySQL + [`verify.ps1`](verify.ps1) или ручной `docker compose`.

### Что поднимает

| Процесс | Порт | Откуда |
|---------|------|--------|
| Platform API (uvicorn, reload) | `8000` | `apps/api` |
| Overlay + `/watch` (Vite dev) | `5173` | `apps/overlay` |
| Dashboard + `/admin` + `/director` (Vite dev) | `5174` | `apps/dashboard` |
| Judge (Vite dev) | `5175` | `apps/judge` |
| Director Agent (optional) | — | `apps/director-agent` (`--fake-obs --fake-webrtc` по умолчанию) |
| MediaMTX (WHIP/WHEP) | `8889` | Docker Compose `--profile whip` (нужен Docker Desktop) |

**Не поднимает:** nginx, mysql-контейнер, OBS.  
MediaMTX можно пропустить: `-SkipMediamtx` (тогда `/watch` WHEP даст connection refused — для Fake: `&media=fake`).  
Vite проксирует `/api` и `/ws` на `:8000` — nginx для dev не нужен.

Перед API: **`alembic upgrade head`** к remote БД (можно `-SkipMigrate`).

### Требования к `.env` (корень репозитория)

```env
MYSQL_HOST=xxxx.twc1.net
MYSQL_PORT=3306
MYSQL_USER=...
MYSQL_PASSWORD=...
MYSQL_DATABASE=...
MYSQL_SSL=1
# MYSQL_SSL_CA=C:/path/to/ca.pem   # если Timeweb требует CA

STK_AGENT_TOKEN=dev_agent_token_change_me
STK_ORGANIZER_USERNAME=organizer
STK_ORGANIZER_PASSWORD=changeme_organizer
STK_DASHBOARD_ORIGIN=http://127.0.0.1:5174
STK_JUDGE_ORIGIN=http://127.0.0.1:5175
STK_WATCH_ORIGIN=http://127.0.0.1:5173
API_PORT=8000
```

| Проверка скрипта | Ошибка |
|------------------|--------|
| `MYSQL_HOST=mysql` | только для Docker Compose |
| `MYSQL_HOST=127.0.0.1` без флага | скрипт для remote; локаль — `-AllowLocalDb` |
| `MYSQL_SSL` выкл. + remote host | предупреждение (Timeweb часто требует TLS) |

Схема переменных: [`.env.example`](../.env.example). Секреты не коммитить.

### Windows (PowerShell)

```powershell
cd C:\BestCSTournaments
.\scripts\dev-remote.ps1 -MatchId m_live
```

Откроются **до 5 окон** PowerShell (API + 3 Vite + Agent) и контейнер **MediaMTX** (Docker). Остановка: **Ctrl+C** в каждом окне; MediaMTX — `docker compose ... --profile whip stop mediamtx`.

**Флаги:**

| Флаг | Эффект |
|------|--------|
| `-MatchId m_live` | id матча в подсказках URL и Agent |
| `-ApiOnly` | только API, без Vite и Agent |
| `-SkipMigrate` | не запускать alembic |
| `-SkipAgent` | без окна director-agent |
| `-SkipMediamtx` | не поднимать MediaMTX (нет WHEP на :8889) |
| `-ObsPassword "..."` | Agent с реальным OBS WS (без `--fake-obs`) |
| `-AllowLocalDb` | разрешить `MYSQL_HOST=127.0.0.1` |

**URL после старта:**

```text
http://127.0.0.1:8000/health
http://127.0.0.1:8000/ready
http://127.0.0.1:5174/admin
http://127.0.0.1:5173/overlay/<matchId>
http://127.0.0.1:5174/director/<matchId>
http://127.0.0.1:5173/watch?token=<invite>
http://127.0.0.1:8889/stk/<matchId>/whep   # MediaMTX (если Docker ок)
http://127.0.0.1:5175/?token=<invite>
```

**Создать матч (PowerShell):**

```powershell
Invoke-RestMethod -Method POST `
  -Uri "http://127.0.0.1:8000/api/v1/matches" `
  -ContentType "application/json" `
  -Body '{"match_id":"m_live","game_server_id":"srv_fake","webhook_secret":"dev_webhook_secret_change_me","map_name":"de_mirage"}'
```

**Agent + OBS вручную** (если `-SkipAgent` или нужен только реальный OBS без автозапуска):

```powershell
cd apps/director-agent
.\stk-director-agent.exe --platform http://127.0.0.1:8000 --match m_live `
  --token dev_agent_token_change_me --fake-obs --fake-webrtc
# real OBS:
.\stk-director-agent.exe ... --obs-password "..." --fake-webrtc
```

Сцены OBS: [`apps/director-agent/templates/README.md`](../apps/director-agent/templates/README.md).

### bash / WSL

Облегчённый стек: **API + overlay + dashboard**. Judge, Director Agent и MediaMTX — только в `dev-remote.ps1`.

```bash
cd /path/to/BestCSTournaments
chmod +x scripts/dev-remote.sh
./scripts/dev-remote.sh m_live
```

Процессы в **фоне одного терминала**; **Ctrl+C** останавливает все.

```bash
API_ONLY=1 ./scripts/dev-remote.sh          # только API
SKIP_MIGRATE=1 ./scripts/dev-remote.sh      # без alembic
ALLOW_LOCAL_DB=1 ./scripts/dev-remote.sh    # localhost MySQL
```

### Связанные документы

- Platform / remote MySQL: [`infra/platform/README.md`](../infra/platform/README.md)
- Owner smoke TZ003: [`workers/developer/notes/TZ003-OWNER-SMOKE.md`](../workers/developer/notes/TZ003-OWNER-SMOKE.md)
- Overlay / OBS Browser Source: [`apps/overlay/README.md`](../apps/overlay/README.md)

### Вспомогательный модуль

[`lib/Import-DotEnv.ps1`](lib/Import-DotEnv.ps1) — загрузка `.env` в процесс (используется `dev-remote.ps1`).

---

## verify — GATE перед merge

```powershell
.\scripts\verify.ps1
```

Локальный pytest по умолчанию смотрит на compose MySQL `:3307` (см. скрипт). Remote БД для verify не обязательна.  
**TZ011:** Fake CI **без** MediaMTX/OBS; баннер VERIFY OK — TZ011. Owner WHIP — [TZ011-OWNER-SMOKE](../workers/developer/notes/TZ011-OWNER-SMOKE.md).  
**TZ009:** Fake CI **без** CS2 DS; Live DS — [TZ009-OWNER-SMOKE](../workers/developer/notes/TZ009-OWNER-SMOKE.md).  
**TZ008:** go test включает Fake WebRTC + unit live_track **без** OBS.  
**TZ016:** compose overlay `docker-compose.broadcast.yml` + `cs2-up.sh` отказ без секретов (без `app_update 730`).

---

## alpha-dry-run — репетиция Tournament Alpha (Fake)

**Когда:** перед днём Alpha / приёмкой TZ007.  
**Что делает автоматически:** проверяет `.env`, артефакты Alpha (runbook + `docs/alpha/*`), опционально миграции, вызывает [`verify.ps1`](verify.ps1).  
**Что делает владелец руками:** поднять API/UI, admin → 4 команды → Fake-матч → director + Fake OBS → судья → overlay/health/audit (см. вывод скрипта, [`docs/ALPHA-RUNBOOK.md`](../docs/ALPHA-RUNBOOK.md), памятки [`docs/alpha/`](../docs/alpha/)).

**Не делает:** live CS2, живой Twitch, автоматизацию кликов в браузере.

```powershell
cd C:\BestCSTournaments
.\scripts\alpha-dry-run.ps1
.\scripts\alpha-dry-run.ps1 -Migrate              # alembic upgrade head
.\scripts\alpha-dry-run.ps1 -MatchId m_ff         # подсказка URL
.\scripts\alpha-dry-run.ps1 -SkipVerify           # только чеклист (не для приёмки)
```

| Флаг | Эффект |
|------|--------|
| `-Migrate` | `alembic upgrade head` в `apps/api` (нужен `.venv` и доступная MySQL) |
| `-SkipVerify` | не вызывать `verify.ps1` (для отладки шагов; **не** для GATE) |
| `-MatchId …` | id в подсказках URL (по умолчанию `m_alpha`) |

**Exit code:** ≠ 0 если нет `.env`/артефактов, упал migrate или `verify.ps1`.  
API down при probe — предупреждение, не провал (стек поднимают руками).

### Итог проверки скриптов (2026-08-15)

| Находка | Статус |
|---------|--------|
| `verify.ps1` (полный GATE) | OK — 167 pytest, фронты, agent |
| `verify.sh` | twin GATE (venv Windows/Linux, whip/broadcast, cs2-up) |
| `dev-remote.sh` | легче `.ps1`: нет judge / agent / MediaMTX |
| Ссылки плагинов Metamod/CSS/MatchZy | HTTP 200 |
| `live_cs2` / WHIP / выездной эфир | gate_ready; owner smoke отдельно |

Связанные smokes: TZ002–006 OWNER-SMOKE · чеклист: ALPHA-RUNBOOK · гайды: `docs/alpha/`.
