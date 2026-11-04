# Сценарий B — живая игра на этом компьютере

Нужны настройки из [podgotovka.md](podgotovka.md) и установленный CS2 (см. [LOCAL-CS2-DS.md](../../infra/game-server/LOCAL-CS2-DS.md)).

## Запуск

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\00-zapusk.ps1
```

Выберите **2** (настоящая игра). На вопрос про матч — **Enter**, если не создавали свой в админке.

Или:

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\03-live-cs2-local.ps1
```

## Игроки

Адрес для подключения в CS2 покажет скрипт в конце (часто `connect 127.0.0.1:27015`).

## Остальные роли

Организатор и ссылки — [roles/organizator.md](roles/organizator.md).  
Режиссёр — [roles/rezhisser.md](roles/rezhisser.md).

## Остановка

**Ctrl+C** во всех окнах запуска.
