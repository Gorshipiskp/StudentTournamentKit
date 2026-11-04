# Скрипты запуска

## Для обычного использования

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\00-zapusk.ps1
```

Параметры в командной строке **не нужны**. Скрипт задаст вопросы.

## Если меню «ломается» в старом PowerShell

Иногда помогает пересохранить файлы в UTF-8 с BOM:

```powershell
cd C:\BestCSTournaments
.\docs\launch\run\_write-utf8bom.ps1
```

Или установите **PowerShell 7** и запускайте через `pwsh`.

Проверка без ручного запуска: `.\docs\launch\run\_test-launch-kit.ps1` (входит в `scripts\verify.ps1`).

## Для автоматики (редко)

Без вопросов: `$env:STK_LAUNCH_NONINTERACTIVE = "1"` перед запуском `01` или `03`.

## Linux (серверы)

```bash
chmod +x docs/launch/run/vps-a-broadcast-up.sh docs/launch/run/vps-b-cs2-up.sh
./docs/launch/run/vps-a-broadcast-up.sh
```

Описание сценариев: [../README.md](../README.md).
