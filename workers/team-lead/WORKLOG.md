## 2026-12-21 — Переключение камеры

- Добавлены применение команд с ноутбука, проверка окна клиента и подтверждение через GSI. Проверены браузер, станция, защита от устаревших команд и тестовые ответы. Клиент CS2 не запускался.

## 2026-12-21 — Сетевая репетиция

- Разделены станции CS2, наблюдателя, OBS и браузерные роли. Проверены сервер с ботами, демо, пауза, повтор и экспорт клипов. Следующий шаг — физическая сеть, наблюдатель и звук. [Отчёт](../../docs/studio/network-report.html).

## 2026-12-21 — Проверка выделенного сервера

- STK.Bridge 0.5.1, боты 5 на 5, пауза, таймер, демо, отдельная Studio. На выходе с CounterStrikeSharp остаётся сбой. [Наблюдения](../../docs/studio/server-check.md).

## 2026-12-21 — Проверки и оформление Studio

- STK.Bridge 0.5.0, отдельный стенд C# ↔ Python, подписи и контроль времени, очередь и доступ по ролям. Тесты Studio 40/40 на обоих хранилищах, плагин 53/53. Обработчики, вызывавшие сбои, оставлены выключенными. Нужна проверка на реальной карте.
- Добавлены переносимые стили, экран подключений и инструкции для участников. В отчёте 21 страница. Лицензию выбирает владелец.

## 2026-12-21 — STK Studio по запросу владельца

- Реализовал отдельную версию турнира и эфира в apps/studio, обновил Bridge. [Отчёт с экранами](../../docs/studio/STK-Studio.pdf).
- Прошли 34 проверки Studio на SQLite и с MySQL, 49 тестов плагина, 356 тестов прежнего API и сценарий в Chrome. Для открытого эфира нужна живая репетиция.

## 2026-12-18 — Аудит готовности первого турнира

- В прототипе и отчёте обновил ники, превью восьми карт и закупку с балансом и силуэтами оружия. Проверил в Chrome при ширине от 390 до 1920 пикселей.
- [Отчёт, 23 страницы](../../docs/audit-2026-12-18/index.html) и [макеты](../../docs/audit-2026-12-18/prototype.html). На отдельной MySQL прошли 353 из 356 тестов API, проверены 3 матча на 4 команды. До выхода нужны сверка сторон, защита счёта, подтверждение судейских решений и живая репетиция.

## 2026-12-18 — Знакомство с проектом по запросу владельца

- Сверил S010 с кодом матча, дуэлей и эфира. Прошли 186 модульных тестов API. На живом стенде стоит проверить связь с Bridge и сохранение настоящей записи матча.

## 2026-08-12 — TZ009 Live CS2 Local (runbook)

- Открыт **TZ009** Live CS2 Local; M=6; developer **ready P1**
- Production Ready → **TZ010**
- Артефакты: `tasks/009_LIVE-CS2-LOCAL.md`, `TZ009-NEW-CHAT.md`

## 2026-08-12 — закрытие TZ008 Live WebRTC

- TZ008 GATE closed; `live_webrtc=done` (@owner real OBS+RTC)
- Encode bump 1080p/3500k (качество); agent пересобран
- **S009** фокус: открыть **TZ009 Production Ready**
- TZ007 Alpha @owner smoke — если ещё open

## 2026-08-11 — закрытие волны + TZ003

- S003 / TZ002 primary GATE закрыт (архив); `live_smoke=blocked` без VPS — вне этой волны
- **S004** открыт: TZ003 Production Slice + PROMPT-RUNBOOK **M=7**; developer **ready P1/7**
- Артефакты: `tasks/003_PRODUCTION-SLICE.md`, `TZ003-NEW-CHAT.md`

## 2026-08-12 — Tournament Alpha

- S007 / TZ006 Broadcast GATE closed; архив S007
- **S008** открыт: TZ007 Alpha + PROMPT-RUNBOOK **M=6**; developer **ready P1/6**
- Артефакты: `tasks/007_TOURNAMENT-ALPHA.md`, `TZ007-NEW-CHAT.md`

## 2026-08-12 — Broadcast Slice

- S006 / TZ005 Tournament GATE closed; архив S006
- **S007** открыт: TZ006 Broadcast + PROMPT-RUNBOOK **M=7**; developer **ready P1/7**
- Артефакты: `tasks/006_BROADCAST-SLICE.md`, `TZ006-NEW-CHAT.md`

## 2026-08-12 — Tournament Slice

- S005 / TZ004 People GATE closed (`live_webrtc=blocked`); архив S005
- **S006** открыт: TZ005 Tournament + PROMPT-RUNBOOK **M=7**; developer **ready P1/7**
- Артефакты: `tasks/005_TOURNAMENT-SLICE.md`, `TZ005-NEW-CHAT.md`

## 2026-08-12 — People Slice

- TZ001–003 GATE closed (Foundation, Game primary, Production Fake OBS)
- **TZ004 People** ранбук M=7; developer ready P1/7
