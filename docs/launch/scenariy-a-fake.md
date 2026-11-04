# Сценарий A — репетиция без игры

Подходит для **первого раза**: админка, режиссёр, судья, табло — без CS2 и без настройки OBS.

## Шаг 1 — запуск (владелец стенда)

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\00-zapusk.ps1
```

Выберите **1** (репетиция). На вопрос про матч — **Enter**, если матч в админке ещё не создавали.

Или сразу репетиция (те же вопросы про матч):

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\01-repeticiya-fake.ps1
```

Откроется несколько окон — **не закрывайте** до конца работы.

## Шаг 2 — проверка (по желанию)

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\04-proverka-health.ps1
```

## Шаг 3 — организатор

[roles/organizator.md](roles/organizator.md) — войти в админку, нажать **Репетиция**, раздать ссылки.

## Шаг 4 — режиссёр и судья

[roles/rezhisser.md](roles/rezhisser.md) · [roles/sudya.md](roles/sudya.md)

## Остановка

**Ctrl+C** в каждом окне, которое открыл запуск.
