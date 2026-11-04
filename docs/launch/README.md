# Запуск STK — инструкции по ролям

> Одна папка: **запуск**, **роли**, **готовые скрипты**.  
> Ничего дописывать в команду не нужно — скрипты задают вопросы сами.  
> Секреты только в корневом `.env` (не в чат).

## Самый простой старт

Открой PowerShell, вставь **две строки** (путь к папке проекта — свой, если не `C:\BestCSTournaments`):

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\00-zapusk.ps1
```

Дальше читай вопросы на экране и жми **Enter**, если подходит вариант «рекомендуется».

## Что спросит `00-zapusk.ps1`

| Пункт меню | Смысл |
|------------|--------|
| 1 — репетиция | Турнир без игры, для первого знакомства |
| 2 — живая игра | CS2 на этом компьютере |
| 3 — панель с кнопками | Dev Desk в браузере |
| 4 — проверка | Отвечает ли система |
| 5 — полная проверка | Для обновления кода (дольше) |

На шаге про **матч**: если матч ещё не создавали в админке — жми **Enter** (учебный вариант). Если организатор уже дал код матча — выбери пункт «вставлю код из админки».

## Подготовка один раз

[podgotovka.md](podgotovka.md) — файл `.env` и первичная настройка.

## Ближайшая репетиция (люди и задачи)

[testovyj-match.md](testovyj-match.md) — состав и список дел.  
[../FORMAT-DUEL.md](../FORMAT-DUEL.md) — тестовый эфир: дуэли, баны, откат, время.  
[etapy.md](etapy.md) — порядок в день теста: кто что включает, когда играет музыка.  
[zhurnal.md](zhurnal.md) — куда пишется журнал, если что-то сломалось.  
[../hot-reload.md](../hot-reload.md) — правка уходит в ветку `live`, машины забирают её сами. Игру и эфир для этого не останавливают.

## Сценарии (подробнее)

- [A — Репетиция без игры](scenariy-a-fake.md)
- [B — Живая игра дома](scenariy-b-live-cs2.md)
- [C — Боевой турнир на серверах](scenariy-c-boj.md)

## Отдельные скрипты (если уже знаете, что нужно)

| Файл | Зачем |
|------|--------|
| [run/00-zapusk.ps1](run/00-zapusk.ps1) | **Начать здесь** |
| [run/01-repeticiya-fake.ps1](run/01-repeticiya-fake.ps1) | Сразу репетиция (тоже спросит про матч) |
| [run/02-dev-desk.ps1](run/02-dev-desk.ps1) | Панель Dev Desk |
| [run/03-live-cs2-local.ps1](run/03-live-cs2-local.ps1) | Сразу живая игра |
| [run/04-proverka-health.ps1](run/04-proverka-health.ps1) | Быстрая проверка |
| [run/05-alpha-dry-run.ps1](run/05-alpha-dry-run.ps1) | Чеклист репетиции |
| [run/06-verify-gate.ps1](run/06-verify-gate.ps1) | Полная проверка кода |

Серверы Linux: [run/vps-a-broadcast-up.sh](run/vps-a-broadcast-up.sh), [run/vps-b-cs2-up.sh](run/vps-b-cs2-up.sh).

## Роли (браузер, без команд)

| Роль | Файл |
|------|------|
| Владелец стенда | [roles/vladelen-stenda.md](roles/vladelen-stenda.md) |
| Организатор | [roles/organizator.md](roles/organizator.md) |
| Режиссёр | [roles/rezhisser.md](roles/rezhisser.md) |
| Судья | [roles/sudya.md](roles/sudya.md) |
| Комментаторы | [roles/kommentatory.md](roles/kommentatory.md) |
| Игроки | [roles/igroki.md](roles/igroki.md) |
| VPS-A | [roles/vps-a-platforma.md](roles/vps-a-platforma.md) |
| VPS-B | [roles/vps-b-cs2.md](roles/vps-b-cs2.md) |

## Адреса в браузере (на этом компьютере)

| Куда | Адрес |
|------|--------|
| Админка и режиссёр | http://127.0.0.1:5174 |
| Табло для OBS | http://127.0.0.1:5173 |
| Судья | http://127.0.0.1:5175 |
| Панель запусков | http://127.0.0.1:5199 |

## Ещё документы

- [PRODUCTION-RUNBOOK.md](../PRODUCTION-RUNBOOK.md) — день матча
- [scripts/README.md](../../scripts/README.md) — для тех, кто настраивает скрипты вручную
