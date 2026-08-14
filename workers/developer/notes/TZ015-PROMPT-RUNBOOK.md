# TZ015 — PROMPT RUNBOOK · Карточки игроков и MVP

> ТЗ: [tasks/015_PLAYER-HUD.md](../../../tasks/015_PLAYER-HUD.md)  
> **M = 5** · P5 = GATE · 1 чат = 1 промпт  
> Фото с TZ013 желательны; вайтлист не блокер  
> Философия: на overlay сразу видно полоску/MVP (Fake/lab), потом живой CS2; не слой «API потом UI»

---

## Трекер

| P | Цель | Статус | Чат / дата |
|---|------|--------|------------|
| 0/5 | План + ТЗ + ранбук | **done** | 2026-08-14 |
| 1/5 | Полоска карточек на overlay + Fake/lab состав | **done** | 2026-08-14 |
| 2/5 | Живые данные с CS2 (Bridge snapshot) + сшивка Steam | **done** | 2026-08-14 |
| 3/5 | Режиссёр: скрыть / авто / всегда | **done** | 2026-08-14 |
| 4/5 | Авто-MVP вместе с победой раунда (не затирать round_win) | **done** | 2026-08-14 |
| 5/5 | Docs + OWNER smoke + GATE | **done** | 2026-08-14 |

Статусы: `pending` · `running` · `done` · `blocked`

---

## Карта промптов → § ТЗ

| P | Читать |
|---|--------|
| 1/5 | §0 · §2 F1 F6 F7 · IngameScene · CONTRACT snapshot · OverlayLab |
| 2/5 | §4 Bridge · GetSnapshot `players` · TZ013 avatar_url |
| 3/5 | §3 режиссёр · overlay/override · F4 F5 |
| 4/5 | §2 F3 · live_fx · EventFx · round_end.mvp |
| 5/5 | §5 Приёмка |

---

## P1/5 — Полоска видна без DS (вертикаль)

### Делать

- Схема overlay `player_cards` + слоты (мок, если сервер пустой)
- Полоска **внизу** `ingame` (F6); пустой состав — не пять нулей (F7)
- Overlay-lab: кнопка показать мок-карточки
- CONTRACT: черновик полей `players[]` (заполнение с DS — P2)
- Fake snapshot может отдать мок-игроков для lab/verify

### Не делать

- Живой Bridge pawn (P2)
- Тумблеры режиссёра (P3)
- MVP FX (P4)
- Новая сцена OBS (F1)

### DoD

- [ ] Lab: полоска внизу с лицами/никами (мок)
- [ ] overlay build OK
- [ ] Старый overlay без `player_cards` не падает

### Проверки

- `npm run build` overlay
- lab мок; snapshot без поля — как раньше

### После P

- WORKLOG; P1=done; **стоп — P2 новый чат**

---

## P2/5 — Состав с сервера (вертикаль)

### Делать

- Bridge: заполнить snapshot.players (деньги, nades, оружие, HP, steam_id, side)
- Platform: сшить steam_id → ник и avatar_url (TZ013); нет в составе — ник с сервера + заглушка (F2)
- Полоска на live overlay показывает **серверные** деньги в закупке (когда DS есть)

### Не делать

- Режим hidden/always (P3) — достаточно показать данные
- MVP

### DoD

- [ ] GetSnapshot не `players: []` на live (или Fake с непустым массивом в verify)
- [ ] Сшивка покрыта тестом (мок игрока Platform)

### Проверки

- pytest snapshot merge
- Fake: players длина > 0
- DS: ручной P5

### После P

- WORKLOG; P2=done; **стоп — P3 новый чат**

---

## P3/5 — Режиссёр включает полоску (вертикаль)

### Делать

- Override: `hidden` / `auto` / `always` (F4 F5)
- Авто: видны в закупке, скрыты в live
- Кнопки в панели режиссёра по-русски: **Карточки игроков**
- Lab переключает те же mode

### Не делать

- MVP (P4)
- Новые OBS-сцены

### DoD

- [ ] Скрыть — полоски нет; Всегда — есть в live; Авто — только buy
- [ ] dashboard + overlay build OK

### Проверки

- override → overlay snapshot.mode
- ручной клик на director

### После P

- WORKLOG; P3=done; **стоп — P4 новый чат**

---

## P4/5 — Авто-MVP (вертикаль)

### Делать

- `round_end.mvp` опционально; Fake отдаёт mvp
- Показ MVP **вместе** с round_win; **запрещено** обнулять round_win (F3)
- Авто-MVP вкл по умолчанию; тумблер выкл; «Скрыть MVP»
- Lab: кнопка MVP с мок-игроком

### Не делать

- Ручной выбор MVP (вне scope)
- Отдельное событие, которое чистит `data.fx` до конца победы

### DoD

- [ ] round_end с mvp: видна победа стороны **и** MVP
- [ ] Авто выкл — только победа стороны
- [ ] Регресс: round_end без mvp как сейчас

### Проверки

- unit live_fx: mvp не стирает round_win
- overlay EventFx + lab
- Fake ingest без mvp — зелёный

### После P

- WORKLOG; P4=done; **стоп — P5 новый чат**

---

## P5/5 — Docs + GATE

### Делать

- OWNER-SMOKE: закупка → карточки; раунд → MVP; тумблеры
- verify Fake OK
- ТЗ **gate_ready**

### Не делать

- Новые фичи сверх багфиксов

### DoD

- [ ] §5 ТЗ в smoke-доке
- [ ] round_win на live не пропадает

### Проверки

- Fake verify; при DS — один раунд buy + round_end

### После P

- WORKLOG; журнал CURRENT 1–3 строки; **стоп**
