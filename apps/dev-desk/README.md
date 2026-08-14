# Dev Desk — единая панель локальных запусков (TZ012)

Одна панель вместо ручного `cd` по папкам: стек сервисов + контекст матча и ссылки.

## Быстрый старт (одна команда)

Из корня репозитория:

```powershell
.\scripts\dev-desk.ps1
```

Откроется UI: **http://127.0.0.1:5199**  
Скрипт сам поднимет Desk API на **http://127.0.0.1:7199**, если порт свободен.

Отдельно только API:

```powershell
.\scripts\dev-desk-api.ps1
```

Оба слушателя — **только localhost** (`127.0.0.1`).

## Что умеет

**Стек (без match ID)**  
Карточки: API, Overlay, Dashboard, Judge, MediaMTX — статус порта, Запустить / Остановить / Открыть / Копировать.  
«Поднять базовый стек» — api → фронты → mediamtx.  
Остановить можно только то, что поднял сам Desk.

**Матч**  
Match ID (память + `?match=`), создать/проверить через Platform API (если `:8000` up), сетка ссылок, «Открыть всё по матчу», Live CS2 (окно `live-cs2-local.ps1`).

## Порты

| Что | Порт |
|-----|------|
| Dev Desk UI | 5199 |
| Dev Desk API | 7199 |
| Platform API | 8000 |
| Overlay | 5173 |
| Dashboard | 5174 |
| Judge | 5175 |
| MediaMTX (WHEP UI) | 8889 |

## Smoke для владельца

Чеклист ≤10 мин: [TZ012-OWNER-SMOKE.md](../../workers/developer/notes/TZ012-OWNER-SMOKE.md)

## Заметки

- Секреты в UI/логи desk не пишутся.
- Desk **не** входит в `verify.ps1` (CI Fake) и его не ломает.
- Коммиты только @owner.
