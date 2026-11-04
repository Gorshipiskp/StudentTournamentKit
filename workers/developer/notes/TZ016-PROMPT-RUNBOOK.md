# TZ016 — PROMPT RUNBOOK · Выездной эфир (local + remote)

> ТЗ: [tasks/016_REMOTE-BROADCAST.md](../../../tasks/016_REMOTE-BROADCAST.md)  
> Ops: [docs/TOURNAMENT-BROADCAST.md](../../../docs/TOURNAMENT-BROADCAST.md) · техника: [TOURNAMENT-BROADCAST-IMPL.md](../../../docs/TOURNAMENT-BROADCAST-IMPL.md)  
> **M = 6** · P6 = GATE · 1 чат = 1 промпт  
> Философия: не форкать продукт; OBS выбирает источник CS; один ПК = старые скрипты + Game Capture

---

## Трекер

| P | Цель | Статус | Чат / дата |
|---|------|--------|------------|
| 0/6 | План + ТЗ + ранбук | **done** | 2026-08-15 |
| 1/6 | MediaMTX: path `cs2/` SRT, WHIP `stk/` жив | **done** | 2026-08-15 |
| 2/6 | Compose боя без mysql-контейнера | **done** | 2026-08-15 |
| 3/6 | Linux CS2: `cs2-up.sh` + плагины в образе | **done** | 2026-08-15 |
| 4/6 | `/watch` live со звуком CS; Fake без звука | **done** | 2026-08-15 |
| 5/6 | OBS-шаблон: два источника на `ingame` | **done** | 2026-08-15 |
| 6/6 | Docs smoke + verify Fake + GATE | **done** (gate_ready) | 2026-08-15 |

Статусы: `pending` · `running` · `done` · `blocked`

---

## Карта промптов → § ТЗ

| P | Читать |
|---|--------|
| 1/6 | §0 · §2 F2 F5 F7 · IMPL §2 · `mediamtx.yml` · compose mediamtx ports |
| 2/6 | §2 F10 · IMPL §5 · `infra/platform/docker-compose.yml` · UPDATE.md |
| 3/6 | §2 F3 F7 · IMPL §7 волна 3 · `deploy-cs2.sh` · `install-local-cs2-plugins.ps1` · CONTRACT |
| 4/6 | §2 F4 F6 F9 · WEBRTC-CONTRACT · `whepClient.ts` · WatchPage |
| 5/6 | §2 F1 F6 · §3 UX · templates/README · BROADCAST-DELAY · alpha/director |
| 6/6 | §5 Приёмка · F3 F5 |

---

## P1/6 — Картинка CS на MediaMTX (вертикаль)

### Делать

- Включить SRT в `mediamtx.yml` (RTMP — запас, не вместо SRT)
- Отдельный path `~^cs2/.+$` рядом с `stk/`. Auth: streamid/passphrase из `.env`, **не** WHIP JWT
- Проброс порта SRT в compose (типично 8890/UDP)
- README MediaMTX + TOURNAMENT-BROADCAST: как публиковать/читать `cs2/<matchId>`
- `.env.example`: имена переменных **без** значений секретов

### Не делать

- Compose overlay без mysql (P2)
- Linux dedicated (P3)
- Звук `/watch` (P4)
- Менять `mediamtx_path()` / `stk/`
- Ломать profile `whip` для дева

### DoD

- [ ] `stk/` WHIP как вчера; unit credentials зелёные
- [ ] В yml есть path `cs2/` и `srt: yes`
- [ ] `verify.ps1` не требует живой SRT-поток
- [ ] Документ: local может **не** использовать `cs2/`

### Проверки

- `apps/api` тесты whip/credentials
- compose config (если трогали yml портов)
- grep: `whip-publish` не выдаёт path `cs2/`

### После P

- WORKLOG; P1=done; **стоп — P2 новый чат**

---

## P2/6 — Боевой Compose (вертикаль)

### Делать

- `infra/platform/docker-compose.broadcast.yml`: api + nginx + mediamtx; **нет** сервиса mysql
- API берёт `MYSQL_HOST` с хоста (Timeweb). Старт с `MYSQL_HOST=mysql` — явный отказ/док «не для боя»
- MediaMTX в этом файле **без** обязательного `--profile whip`
- Дев-compose **не удалять**. UPDATE.md: когда какой файл
- Артефакт в `verify.ps1` (наличие overlay-файла), без подъёма VPS

### Не делать

- Переводить `verify` на обязательный broadcast-compose up
- `cs2-up.sh` (P3)
- Звук watch (P4)
- Coturn обязательным в бою

### DoD

- [ ] `docker compose -f …yml -f …broadcast.yml config` проходит с `.env.example` заглушками
- [ ] Дев: `dev-remote.ps1` / старый compose как вчера
- [ ] F10 отражён в README platform

### Проверки

- compose config quiet
- `verify.ps1` Fake OK

### После P

- WORKLOG; P2=done; **стоп — P3 новый чат**

---

## P3/6 — Dedicated снос/подъём (вертикаль)

### Делать

- `scripts/cs2-up.sh`: нет `PLATFORM_URL` / `CS2_WEBHOOK_SECRET` / `STK_SERVER_ID` → **exit ≠ 0**, dedicated не стартует
- Linux-установщик плагинов (аналог Windows-скрипта): Metamod + CSS + MatchZy + STK.Bridge в дерево CS2
- `deploy-cs2.sh`: либо вызывает установщик, либо честный указатель; не оставлять только dry-run-чеклист как единственный путь
- Док цикла: первый образ → snapshot хостера → `cs2-up.sh`
- Windows: `live-cs2-local.ps1` и `install-local-cs2-plugins.ps1` **не ломать**

### Не делать

- `steamcmd app_update 730` в CI / verify
- Менять CONTRACT событий ради деплоя
- Звук watch (P4)
- Требовать VPS в GATE Fake

### DoD

- [ ] `cs2-up.sh` без секретов падает
- [ ] `bash -n` / dry-run установщика зелёный
- [ ] В доке явно: CI не качает CS2
- [ ] LOCAL-CS2-DS.md ссылается: Windows отдельно, Linux — этот скрипт

### Проверки

- shellcheck или `bash -n` если есть bash
- Windows скрипты: не регресс путей (grep usage)

### После P

- WORKLOG; P3=done; **стоп — P4 новый чат**
- Эскалация devops, если нет Linux-окружения: скрипты + док, owner собирает первый образ

---

## P4/6 — Кастеры слышат CS (вертикаль)

### Делать

- Protocol 2 / `?media=whep`: проигрывать audio track, если есть
- Protocol 1 Fake: **без** аудио (F4)
- WEBRTC-CONTRACT: F4 уточнить (Fake off; live WHEP optional audio). ADR-037 / F6: нет **минуты** Twitch на WHIP, база remote — не этот P
- WatchPage: не требовать аудио (нет дорожки → просто видео, без падения)
- Док mix-minus: WHIP без микрофонов комментаторов (операционка OBS)

### Не делать

- Voicemeeter, Discord как канон
- Менять лимит 2 WHEP
- Сдвигать overlay под SRT кодом (P5/репетиция)
- Включать звук в Fake signaling

### DoD

- [ ] Overlay test: Fake path без регресса
- [ ] Live WHEP с audio track не игнорит звук
- [ ] Контракт обновлён; verify Fake OK

### Проверки

- `apps/overlay` `npm test` + build
- unit/watchAuth если трогали

### После P

- WORKLOG; P4=done; **стоп — P5 новый чат**

---

## P5/6 — OBS: local и remote на одной `ingame` (вертикаль)

### Делать

- `templates/README.md`: источники `CS2 local` (Game Capture) и `CS2 remote` (Media Source `cs2/…`); не два имени сцены
- Таблица задержек: local 0–1 с; remote база ~5 с; минута только соцсети
- Памятка режиссёра / TOURNAMENT-BROADCAST: как переключить глаз
- Не код Agent, если не нужно: Agent по-прежнему шлёт `ingame`

### Не делать

- Сцену `ingame-remote`
- Автоматический delay из dashboard
- Мультистрим-плагин в репо (только док: Aitum / один NVENC на три площадки)

### DoD

- [ ] По шаблону владелец собирает коллекцию без новых имён сцен
- [ ] F1 F6 проговорены в шаблоне
- [ ] Ссылки из TOURNAMENT-BROADCAST §11/13 согласованы

### Проверки

- Нет расхождения с BROADCAST-DELAY (минута ≠ база)

### После P

- WORKLOG; P5=done; **стоп — P6 новый чат**

---

## P6/6 — Docs + GATE

### Делать

- `TZ016-OWNER-SMOKE.md` ≤10 мин = §5 ТЗ (local ПК + remote насколько доступно)
- `verify.ps1` Fake OK; артефакты P1–P5 (yml, compose.broadcast, cs2-up, smoke)
- ТЗ **gate_ready**
- Журнал CURRENT; IMPL волны 1–5 отметить сделанными в доке кратко

### Не делать

- Новые фичи сверх багфиксов
- Обязательный живой VPS-B в CI

### DoD

- [ ] §5 в smoke-доке
- [ ] Один ПК в чеклисте первым пунктом
- [ ] verify VERIFY OK

### Проверки

- Fake verify; при возможности — SRT loopback и `/watch` со звуком

### После P

- WORKLOG; журнал CURRENT; **стоп** — ждёт @owner smoke → done
