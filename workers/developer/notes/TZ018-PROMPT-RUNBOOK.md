# TZ018 — PROMPT RUNBOOK · Рофл 18+ · донаты · хаос

> ТЗ: [tasks/018_CHAOS-DONATIONS.md](../../../tasks/018_CHAOS-DONATIONS.md)  
> Видение: [docs/CHAOS-TOURNAMENT.md](../../../docs/CHAOS-TOURNAMENT.md)  
> **M = 5** · P5 = GATE · 1 чат = 1 промпт  
> Философия: сначала режиссёр «Запустить сейчас» + broadcast в lab; потом очередь; потом касса; потом Bridge

---

## Трекер

| P | Цель | Статус | Чат / дата |
|---|------|--------|------------|
| 0/5 | Видение + ТЗ + ранбук | **done** | 2026-09-18 |
| 1/5 | Каталог + fire director + broadcast overlay + lab | pending | |
| 2/5 | Очередь донатов (sim/lab) + «Выпустить следующий» | pending | |
| 3/5 | Webhook кассы + audit + admin chaos flag | pending | |
| 4/5 | Bridge: 1–2 game-события с нёрфом | pending | |
| 5/5 | Smoke + verify Fake + GATE | pending | |

Статусы: `pending` · `running` · `done` · `blocked`

---

## Карта промптов → § ТЗ

| P | Читать |
|---|--------|
| 1/5 | §0 · §2 F1 F4 F5 F6 F8 · §3 режиссёр · §5 fire flow · §4 broadcast ids |
| 2/5 | §2 F4 · §3 очередь · §5 queue · donation cooldown |
| 3/5 | §2 F7 · §5 webhook · §3 админ |
| 4/5 | §2 F2 F3 · §4 game ids · Bridge |
| 5/5 | §6 Приёмка · F5 F8 |

---

## P1/5 — Режиссёр запускает любое событие (вертикаль)

### Делать

- Флаг `chaos_mode` на матч (admin или seed Fake)
- Каталог событий v1: минимум 3× `broadcast` (`caster_letter`, `caster_silent`, `donor_shoutout`)
- `POST .../chaos/fire` `{ event_id }` → source `director`; **без очереди и без кулдауна донатов** (F4,F5)
- Пульт: список каталога + кнопка **«Запустить сейчас»** на каждой строке
- Overlay `data.chaos.active` + таймер/буква; подпись «От шоу»
- Audit запись (F6)
- Overlay-lab или director Fake: fire без webhook
- Unit: non-chaos match → отказ

### Не делать

- Webhook кассы (P3)
- Очередь FIFO (P2) кроме пустого stub
- Bridge game (P4)
- Pay-to-win asymmetric events

### DoD

- [ ] Director: «Запустить сейчас» на `caster_letter` — титр и таймер на overlay
- [ ] F5: любое enabled событие из каталога, не только из очереди
- [ ] Audit `source=director`
- [ ] Default match без chaos — fire 403

### Проверки

- API unit fire + merge overlay
- lab/director ручной smoke

### После P

- WORKLOG; P1=done; **стоп — P2 новый чат**

---

## P2/5 — Очередь донатов (вертикаль)

### Делать

- Enqueue API (internal + lab `POST .../chaos/sim-donate`)
- Director: очередь, «Выпустить следующий», удаление
- При release: source `donation` или `lab_sim`; **кулдаун и phase** только здесь (F4)
- Director «Запустить сейчас» **по-прежнему** обходит очередь (регрессия F5)
- Overlay: имя/текст доната после фильтра (F11 базовый фильтр)

### Не делать

- Живая касса (P3)
- Bridge

### DoD

- [ ] Sim-donate → queue → release ≠ director fire
- [ ] Director fire во время непустой очереди — сразу, очередь не трогается

### Проверки

- API integration queue + fire

### После P

- WORKLOG; P2=done; **стоп — P3 новый чат**

---

## P3/5 — Webhook + админ (вертикаль)

### Делать

- Webhook endpoint + HMAC (F7); idempotency
- Admin: chaos на турнир, редакт pricing/enabled в каталоге
- Mapping сумма → event_id (конфиг)
- `.env.example` без секретов

### Не делать

- Новые game events beyond P4 scope

### DoD

- [ ] Подписанный webhook кладёт в очередь
- [ ] Повтор external_id не дублирует

### Проверки

- unit webhook; manual curl с secret

### После P

- WORKLOG; P3=done; **стоп — P4 новый чат**

---

## P4/5 — Игровой хаос на DS (вертикаль)

### Делать

- Bridge: минимум `meteor` **или** `grenade_party` с F2/F3 caps
- fire(game): команда на сервер + overlay titr
- Director fire game — тот же путь (F5); confirm в UI при live round (не блок lab)
- Fake DS: log/no-op acceptable for GATE if no DS in CI

### Не делать

- Все id из §4 сразу
- Asymmetric damage

### DoD

- [ ] Один game event на live DS с нёрфом
- [ ] Director запуск game вне очереди работает

### Проверки

- Bridge unit; manual DS

### После P

- WORKLOG; P4=done; **стоп — P5 новый чат**

---

## P5/5 — GATE

### Делать

- `TZ018-OWNER-SMOKE.md` ≤10 мин = §6
- verify Fake OK
- ТЗ gate_ready
- CURRENT журнал

### DoD

- [ ] §6 чеклист
- [ ] F5 в smoke явно
- [ ] verify VERIFY OK

### После P

- WORKLOG; **стоп** — @owner smoke. Коммиты @owner.
