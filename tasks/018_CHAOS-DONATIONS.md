# ТЗ 018 — Рофл-турнир 18+ · донаты и хаос-события

| Поле | Значение |
|------|----------|
| **Статус** | **ready** (P0: видение + ТЗ + ранбук; код не начат) |
| **Owner** | @owner |
| **Исполнитель** | developer (+ devops для webhook/секретов) |
| **Этап roadmap** | Новая линия продукта · overlay · Bridge · director |
| **Предыдущий** | TZ015 HUD · TZ017 переходы (параллельно возможно) |
| **Следующий** | — |

**Видение:** [docs/CHAOS-TOURNAMENT.md](../docs/CHAOS-TOURNAMENT.md)  
**Ранбук:** [TZ018-PROMPT-RUNBOOK.md](../workers/developer/notes/TZ018-PROMPT-RUNBOOK.md) · **M = 5** · P5 = GATE

Неофициальный 18+ рофл-формат в факультете; коммерция через внешнюю кассу; зрители покупают события; **режиссёр может запустить любое событие вне очереди** (тесты и эфир).

---

## 0. Цель (для людей)

Сделать турнир **шоу ради смеха**: мат, жёсткие шутки, приколы для участников и зрителей.

Зрители донатят **фиксированные суммы** и вызывают события — метеор, эпидемия, «взрыв гранат в инвентарях», задания комментаторам и т.д. Донат **не** должен быть способом гарантированно выиграть: симметричный, необязательно смертельный хаос.

**Режиссёр** на пульте видит каталог, очередь донатов и может **в любой момент нажать «Запустить»** на любом событии — без оплаты и **минуя очередь** (обязательно для тестов; в эфире — «от шоу»).

---

## 1. Scope

**В scope:**

- Флаг турнира/матча **режим chaos** (18+, отдельные дефолты UI)
- **Каталог событий** (конфиг на турнир): id, цена, тип `game` | `broadcast`, симметрия, кулдаун донатов, окно активации
- **Очередь донатов** на матч: FIFO, лимиты за раунд/карту, модерация текста
- **Ручной запуск режиссёром** любого события из каталога: вне очереди, без списания, без кулдауна очереди донатов; источник `director` в аудите
- **Lab / Fake**: симуляция доната и кнопки «Запустить событие» без кассы и без DS (broadcast-события полностью; game — с Fake CS2 или заглушкой)
- Overlay: титры, таймеры заданий комментаторам, «сработало событие X»
- API: webhook приёма доната (подпись), enqueue, `POST` режиссёра «fire event»
- Bridge (волна 2+): минимум одно игровое событие с нёрфом; контракт команды на сервер
- Аудит: кто, когда, source, event_id, match_id

**Вне scope v1:**

- Встроенная оплата картой в STK (только внешняя касса)
- Ставки, пул на победителя, NFT
- Автоматическая модерация мата в голосе комментаторов
- Гарантия «официального» рейтинга Faceit
- Новые сцены OBS (F1 TZ016/TZ017)
- События, нацеленные на одну команду/игрока без симметрии (запрещены в каталоге v1)

**Уже есть:**

- Director `/director`, `postOverride`, production PATCH
- Overlay snapshot, EventFx, ActionFeed, lab
- Bridge, Fake match, judge pause
- Карточки, MVP, round_win (не затирать)

---

## 2. Frozen (не менять без TL)

- **F1:** Режим **chaos** включается явно на турнир/матч; без флага — старый нейтральный STK, каталог недоступен.
- **F2:** **Pay-to-win запрещён:** игровые события v1 — только **симметричные** или **нейтральные по карте** (метеор в random point, эпидемия 1v1 по сторонам). Нет «damage only T».
- **F3:** Cap урона и частоты на игровых событиях в **конфиге каталога**; код не hardcode «убить всех».
- **F4:** Очередь донатов: кулдауны и «только freeze / между раундами» — для `source: donation` и `source: lab_sim`. **`source: director` обходит очередь и кулдаун очереди**; может срабатывать в любой момент, если режиссёр нажал (предупреждение в UI, не блокер).
- **F5:** Режиссёр может запустить **любое** событие из **активного каталога** матча одной командой «Запустить сейчас»; отдельно от «Выпустить следующий из очереди донатов».
- **F6:** Каждый запуск пишется в **audit** (`director` | `donation` | `lab_sim` | `webhook_pending`).
- **F7:** Секреты webhook кассы только в `.env`; не в git, не в `workers/`.
- **F8:** `verify.ps1` Fake **без** живой кассы и без обязательного chaos на всех матчах.
- **F9:** Коммиты только @owner.
- **F10:** Судья: пауза матча как сейчас; опционально «отменить следующий в очереди» — не откатывает уже запущенное игровое событие на сервере (v1).
- **F11:** Текст доната на overlay — после фильтра/модерации; 18+ контент допустим в **правилах турнира**, не в оскорблениях по защищённым признакам (организатор блокирует вручную).

---

## 3. UX

### Зритель

Прайс-лист (страница организатора или описание стрима) → оплата на стороне кассы → событие в очереди → в эфире титр и эффект.

### Режиссёр (пульт)

| Блок | Действия |
|------|----------|
| Очередь донатов | Список, «Выпустить следующий», «Удалить», «Очистить» |
| Каталог | Каждая строка: название, тип game/broadcast, **«Запустить сейчас»** (F5) |
| Статус | Последнее событие, source, время; предупреждение при game в live round |
| Lab-режим | То же на Fake-матче без webhook |

Подписи по-русски, без внутренних id в UI (id — в debug).

### Комментаторы

Видят задание на `/watch` или отдельной подсказке: буква, таймер, «только жесты».

### Overlay

- Активное chaos-событие: заголовок, таймер (broadcast), имя донатера если `donation`
- Ручной запуск: «От шоу» или без донатера
- Не перекрывать центр кадра насмерть (как карточки TZ015)

### Админ

- Включить chaos на турнир
- Редактировать каталог (цены, вкл/выкл события)
- Webhook URL + rotate secret (devops)

---

## 4. Каталог событий (v1 — полный перечень идеи)

Реализация по волнам; все id ниже **зарегистрированы**, даже если v1 кодит только часть.

### Игровые (`type: game`)

| id | Описание | Симметрия | Нёрф (обяз.) |
|----|----------|-----------|--------------|
| `meteor` | Урон в случайной точке карты | neutral | radius, max_damage, no wallhack placement |
| `epidemic` | 1 carrier CT + 1 T, spread radius, dot damage | symmetric | low dps, max infected, reset round |
| `grenade_party` | Detonate all nades in inventories | symmetric | per-type effect, damage cap |
| `earthquake` | Camera shake + small damage | symmetric | cap |
| `money_rain` | +$ equal both teams | symmetric | freeze only |
| `flash_world` | Flash all players briefly | symmetric | short blind |
| `slippery` | Reduced friction joke | symmetric | timed, low impact |

### Эфир (`type: broadcast`)

| id | Описание |
|----|----------|
| `caster_letter` | Говорить N сек только на букву (param `letter`) |
| `caster_silent` | Только жесты N сек |
| `caster_echo` | Подсказка OBS-фильтра режиссёру |
| `donor_shoutout` | Титр с текстом доната |
| `random_fact` | Заготовленный или mod-текст рофла |

### Параметры каталога (JSON/schema)

```text
event_id, title_ru, type, price_rub (nullable for director-only test entries),
symmetric (bool), donation_cooldown_sec, allowed_phases[],
game_payload (event-specific), broadcast_payload (duration_sec, letter, …),
enabled (bool)
```

---

## 5. Техника

| Слой | Пути / решение |
|------|----------------|
| Domain | `chaos_events`, `chaos_queue`, `chaos_audit`; match flag `chaos_mode` |
| API | `POST /matches/{id}/chaos/fire` (director auth); `POST /webhooks/donation/{provider}`; `GET queue` |
| Director UI | `DirectorPage` блок Chaos или `ChaosPanel.svelte` |
| Overlay | `data.chaos.active`, `data.chaos.banner`; компонент `ChaosBanner.svelte` |
| Bridge | `StkChaosPlugin` или расширение Bridge: `stk_chaos <json>` RCON / server command idempotent |
| Fake | Enqueue + fire без webhook; game events no-op или log on Fake DS |

### Поток запуска

```text
fire(event_id, source):
  validate catalog + chaos_mode
  if source == donation: check queue head + cooldown + phase
  if source == director: skip queue and donation cooldown (F4,F5)
  write audit
  if type == broadcast: merge overlay chaos.active
  if type == game: command Bridge (+ optional overlay titr)
```

### Webhook доната (v1 контракт черновик)

- Поля: `external_id`, `amount`, `currency`, `message`, `event_sku` или mapping amount→event_id
- Идемпотентность по `external_id`
- Неверная подпись → 401, без enqueue

---

## 6. Приёмка (@owner)

- [ ] Chaos-матч в lab: режиссёр **«Запустить сейчас»** на broadcast-событии — overlay без очереди
- [ ] То же на `caster_letter` — таймер на `/watch`
- [ ] Очередь: симулированный донат → «Выпустить следующий»; director fire **не** требует доната
- [ ] Audit: видны `director` vs `donation`
- [ ] На non-chaos матче API fire → 403/404
- [ ] Одно игровое событие на тестовом DS с нёрфом (если в scope волны Bridge)
- [ ] `verify.ps1` Fake OK (chaos не ломает default matches)
- [ ] Документ CHAOS-TOURNAMENT и F2/F4/F5 выполнимы по чеклисту smoke

---

## 7. Промпты

См. ранбук **M = 5**. P5 = GATE.

## 8. Риски

| Риск | Митигация |
|------|-----------|
| Pay-to-win | F2, F3, symmetric catalog |
| Director spam | UI confirm для game в live; не блокировать тесты |
| Webhook fraud | HMAC, idempotency |
| Server crash | One event per release, caps |
| Репутация | F1 отдельный режим, docs |
