# TZ012 — PROMPT RUNBOOK · Dev Desk

> ТЗ: [tasks/012_DEV-DESK.md](../../../tasks/012_DEV-DESK.md)  
> **M = 5** · P5 = GATE · 1 чат = 1 промпт  
> Философия: одна панель = оркестрация существующих скриптов + стиль эфира; не второй Platform

---

## Трекер

| P | Цель | Статус | Чат / дата |
|---|------|--------|------------|
| 0/5 | План + ТЗ + ранбук | **done** | 2026-08-14 |
| 1/5 | Desk API + реестр процессов + health | **done** | 2026-08-14 |
| 2/5 | UI: шапка + блок без match ID (карточки Start/Stop/Open) | **done** | 2026-08-14 |
| 3/5 | Блок матча: выбор/создание, URL, пресеты «открыть всё» | **done** | 2026-08-14 |
| 4/5 | Полировка UX/стиль + фишки (pulse, copy toast, ?match=, стек-пресет) | **done** | 2026-08-14 |
| 5/5 | Docs + OWNER smoke + GATE | **done** | 2026-08-14 |

Статусы: `pending` · `running` · `done` · `blocked`

---

## Карта промптов → § ТЗ

| P | Читать |
|---|--------|
| 1/5 | §0 · §1 · §2 Frozen · §4 техника · `scripts/dev-remote.ps1` · `Import-DotEnv` |
| 2/5 | §3 UX колонка A · ui-tokens · overlay/dashboard visual language |
| 3/5 | §3 колонка B · matches API · overlay-lab · live-cs2-local (вызов окном) |
| 4/5 | §3 фишки · §2 F6 · добить анимации/пустоты |
| 5/5 | §5 Приёмка · scripts/README · NEW-CHAT не нужен |

---

## P1/5 — Desk API + process registry

### Делать

- Skeleton `apps/dev-desk/` (или `tools/dev-desk/`): FastAPI **только 127.0.0.1:7199**
- Реестр процессов (id, имя RU, port, start/stop strategy)
- Start/stop через runner scripts + PID registry file (безопасный stop своих PID)
- `GET /health` desk + `GET /api/processes` статусы (port/http probe)
- Переиспользовать `.env` через существующий loader / чтение root `.env`
- Не логировать секреты

### Не делать

- Полный UI (P2)
- Match picker (P3)
- Переписывать `dev-remote.ps1` целиком
- Слушать 0.0.0.0

### DoD

- [x] Desk API поднимается; curl статусов отвечает
- [x] Можно start/stop хотя бы `api` или одного vite-процесса из API
- [x] Frozen F1 F2 F4 F5 ок

### Проверки

- `curl http://127.0.0.1:7199/api/processes`
- Start → порт жив → Stop → порт мёртв (на одном процессе) — **judge :5175 OK**

### После P

- WORKLOG; трекер P1=done; **стоп — P2 новый чат**

---

## P2/5 — UI блок без match ID

### Делать

- Vite+Svelte desk UI на **:5199**, proxy на desk API :7199
- Шапка + сетка карточек инфра/фронтов
- Кнопки Запустить / Остановить / Открыть
- Подключить `@stk/ui-tokens`; тёмный bone/amber язык
- Пустые/ошибочные состояния понятным русским

### Не делать

- Match block (P3)
- Полировку анимаций до блеска (P4)
- Docker kill сложных compose edge-cases сверх start profile whip

### DoD

- [x] Открыл :5199 — вижу статусы без match ID
- [x] Start/Stop с карточки работает через desk API
- [x] Open открывает URL сервиса

### После P

- WORKLOG; P2=done; **стоп — P3 новый чат**

---

## P3/5 — Блок матча

### Делать

- Контекст match ID (input + запоминание)
- Список/создание матча через Platform API (если API up)
- Сетка ссылок: overlay, director, overlay-lab, judge
- Пресет «Открыть всё по матчу»
- Кнопка/подсказка Live CS2 → `live-cs2-local.ps1 -MatchId …` (отдельное окно)
- Staff/watch URL — если получается без усложнения auth

### Не делать

- Полный турнирный CRUD
- Ломать dashboard MatchOps

### DoD

- [ ] Сменил match ID → все ссылки обновляются
- [ ] «Открыть всё» открывает нужные вкладки
- [ ] Без API — честное сообщение, локальные URL всё равно считаются

### После P

- WORKLOG; P3=done; **стоп — P4 новый чат**

---

## P4/5 — Стиль и фишки

### Делать

- Пульс авто-refresh статусов
- Copy URL + короткий toast
- `?match=` гидратация
- Пресет «Поднять базовый стек» (api+fronts±mediamtx)
- Микро-анимации карточек/статусов в духе overlay FX (без тяжёлого motion)
- Убрать визуальный шум; один экран без скролла на 1080p если возможно

### Не делать

- Новые процессы в реестре без нужды
- Electron

### DoD

- [ ] Панель «прикольная» и читаемая @owner с первого экрана
- [ ] Фишки из §3 ТЗ закрыты

### После P

- WORKLOG; P4=done; **стоп — P5 новый чат**

---

## P5/5 — Docs + GATE

### Делать

- `apps/dev-desk/README.md` + запись в `scripts/README.md`
- Команда одного входа (например `.\scripts\dev-desk.ps1`)
- OWNER smoke чеклист ≤10 мин в notes
- verify: desk не ломает существующий `verify.ps1` (не обязателен в CI, но не мешает)
- Трекер P5=done; статус ТЗ `gate_ready`

### Не делать

- Новые фичи сверх багфиксов приёмки

### DoD

- [ ] @owner по README поднимает desk без рассказа «зайди в три папки»
- [ ] §5 ТЗ чеклист отмечен в smoke-доке

### После P

- WORKLOG; журнал CURRENT 1–3 строки; **стоп**
