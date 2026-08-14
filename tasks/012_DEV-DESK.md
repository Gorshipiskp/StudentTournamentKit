# ТЗ 012 — Dev Desk (единая панель запусков)

| Поле | Значение |
|------|----------|
| **Статус** | **gate_ready** (ждёт owner smoke) |
| **Owner** | @owner |
| **Исполнитель** | developer |
| **Этап roadmap** | DX / local alpha ops |
| **Предыдущий** | TZ011 overlay lab / live scripts |
| **Следующий** | TZ013 SteamID + аватар |

**Ранбук:** [TZ012-PROMPT-RUNBOOK.md](../workers/developer/notes/TZ012-PROMPT-RUNBOOK.md) · **M = 5**

---

## 0. Цель (для людей)

Одна панель вместо ручного хождения по папкам: видно, что запущено, что нужно поднять, какой матч выбран, и куда открыть overlay / director / lab / watch.

Два ясных блока:

1. **Стек без match ID** — Docker/MediaMTX, API, Vite-фронты, (опц.) Agent без матча.  
2. **Контекст матча** — выбрать/создать match ID → ссылки и действия, которым он нужен.

Стиль — как у эфира (BMM tokens: Sora · bone/amber · near-black), не «серая админка».

---

## 1. Scope

**В scope:**

- Локальный **Dev Desk**: UI + тонкий локальный API оркестрации (Windows-first)
- Реестр процессов поверх существующих скриптов (`dev-remote.ps1`, compose whip, vite apps, agent)
- Health по портам / HTTP (`:8000/health`, Vite, MediaMTX)
- Блок **без match ID**: start/stop/status карточки
- Блок **с match ID**: выбор матча (API list/create), копирование URL, «открыть в браузере»
- Глубокие ссылки: overlay, director, judge, overlay-lab, watch (если есть invite)
- Пресет «поднять стек» + «открыть всё по матчу»
- Запомнить последний match ID (localStorage / desk state file)
- Документация: `scripts/README.md` + короткий OWNER how-to

**Вне scope:**

- Прод-деплой VPS / CI замена `verify.ps1`
- Управление CS2 DS процессом kill (только подсказка / ссылка на `live-cs2-local.ps1`)
- Секреты в UI (пароли не показывать; только факт «.env загружен»)
- Electron / системный трей (v2)
- Полный стриминг логов в UI (v2; в v1 — «открыть окно процесса» / путь к runner)

**Уже есть (переиспользовать):**

- `scripts/dev-remote.ps1`, `live-cs2-local.ps1`, `Import-DotEnv.ps1`
- compose profile `whip` / MediaMTX
- Dashboard/overlay/judge порты; `/overlay-lab`
- Platform API: matches, health, staff-links

---

## 2. Frozen (не менять без TL)

- **F1:** Desk **не** заменяет Platform API — только локальная оркестрация + ссылки на уже существующие сервисы
- **F2:** Источник правды запусков — существующие `.ps1` / `docker compose`; desk их вызывает, не дублирует бизнес-логику матча
- **F3:** Match ID всегда явный в блоке 2; блок 1 не требует match ID
- **F4:** Без секретов в git и в чате; `.env` только читать локально на машине @owner
- **F5:** ASCII-safe PowerShell helpers (как `install-local-cs2-plugins.ps1`)
- **F6:** Стиль UI = `packages/ui-tokens` (не новый фиолетовый/Inter стек)

---

## 3. UX (человеческий)

### Экран

| Зона | Содержание |
|------|------------|
| Шапка | «Dev Desk» · статус API · последний match · кнопка «Обновить» |
| Колонка A | **Инфра и фронты** — карточки с точкой статуса, Start / Stop / Open |
| Колонка B | **Матч** — поле/селект match ID, создать матч, сетка ссылок, пресеты |
| Низ | Однострочные подсказки («нужен Docker», «API не на :8000») |

### Карточка процесса

- Имя по-русски («API платформы», не `uvicorn`)
- Порт / URL
- Статус: работает / нет / неизвестно (цвет + точка)
- Действия-глаголы: **Запустить** · **Остановить** · **Открыть**

### Фишки (входят в 5 промптов)

1. Пульс статусов (периодический health)
2. Один клик «Поднять базовый стек»
3. Один клик «Открыть всё по матчу» (overlay + director + lab)
4. Копирование URL с тостом
5. Пресет match из query `?match=`
6. Визуальный акцент как у overlay FX (линии, amber), без перегруза

---

## 4. Техника

| Компонент | Решение |
|-----------|---------|
| UI | `apps/dev-desk` — Svelte + Vite, alias `@stk/ui-tokens`, порт **5199** |
| Desk API | `apps/dev-desk/server` или `tools/dev-desk` — FastAPI **127.0.0.1:7199** only |
| Процессы | Запуск через runner scripts в `%TEMP%/stk-dev-runners` (как `dev-remote`) + PID-файл реестра |
| Health | TCP/HTTP probe известных портов |
| Match list | Прокси/клиент к Platform `GET/POST /api/v1/matches` (если API up) |

### Реестр (без match ID)

| id | Человеческое имя | Как поднять |
|----|------------------|-------------|
| `api` | API платформы | uvicorn через venv |
| `dashboard` | Организатор / режиссёр | vite :5174 (или как в скрипте) |
| `overlay` | Overlay + lab | vite :5173 |
| `judge` | Судья | vite judge |
| `mediamtx` | Картинка WHIP/WHEP | `docker compose --profile whip` |
| `agent` | Director Agent | опционально; без match — fake/ожидание |

### Действия с match ID

| Действие | Результат |
|----------|-----------|
| Выбрать / создать матч | Контекст desk |
| Ссылки | overlay, director, overlay-lab, judge |
| Live CS2 | Подсказка / запуск `live-cs2-local.ps1 -MatchId …` (окно) |
| Staff links | если API+organizer доступны — показать watch URL |

---

## 5. Приёмка (@owner)

- [ ] Desk открывается одной командой из README
- [ ] Блок без match: видно статусы; Start поднимает API/фронт без ручных `cd`
- [ ] Блок с match: задал ID → кнопки открывают правильные URL
- [ ] «Поднять базовый стек» и «Открыть всё по матчу» работают
- [ ] Стиль узнаваем (tokens), панель удобна на одном экране
- [ ] Нет секретов в UI/логах desk

---

## 6. Промпты

См. ранбук **M=5**. P0 (этот документ) = план. Исполнение = P1…P5 в отдельных чатах.
