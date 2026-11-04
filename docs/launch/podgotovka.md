# Подготовка (один раз)

**Машина:** ПК с клоном репозитория, путь ниже — пример; подставь свой.

## 1. Файл окружения

```powershell
cd C:\BestCSTournaments
Copy-Item .env.example .env
```

Открой `.env` в редакторе. Минимум для разработки с облачной MySQL (Timeweb):

```env
MYSQL_HOST=xxxx.twc1.net
MYSQL_PORT=3306
MYSQL_USER=...
MYSQL_PASSWORD=...
MYSQL_DATABASE=...
MYSQL_SSL=1

STK_ORGANIZER_USERNAME=organizer
STK_ORGANIZER_PASSWORD=...
STK_AGENT_TOKEN=...
STK_SESSION_SECRET=...
CS2_WEBHOOK_SECRET=...
```

Для сценария **B** добавь `CS2_INSTALL_DIR` и при живом OBS — `STK_OBS_URL`, `STK_OBS_PASSWORD` (см. `.env.example`).

Когда платформа уже запущена, те же поля — в админке, экран «Настройки»: у каждого написано, что это и где взять значение. Пока сервер не поднят, список тот же в [`.env.example`](../../.env.example). Куда смотреть: [env-cheatsheet.md](env-cheatsheet.md).

## 2. Python API (первый раз)

```powershell
cd C:\BestCSTournaments\apps\api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Скрипты `dev-remote` и `live-cs2-local` создают venv сами, если его нет.

## 3. Первый запуск

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\00-zapusk.ps1
```

Выберите репетицию (пункт 1), на вопросы про матч — **Enter**.

Полная техническая проверка кода (для разработчиков): `.\docs\launch\run\06-verify-gate.ps1`

## 4. Docker (опционально)

Нужен для **MediaMTX** в `dev-remote` и для офлайн-стека с MySQL в контейнере. Установи Docker Desktop на Windows.

---

Дальше: [README.md](README.md) → выбери сценарий A, B или C.
