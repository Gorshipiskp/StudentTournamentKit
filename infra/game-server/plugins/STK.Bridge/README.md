# STK.Bridge — CounterStrikeSharp plugin

Тонкий слой между **MatchZy**/CS2 и Platform: нормализованные webhooks, heartbeat, приём whitelist-команд.

Контракт: [`../../CONTRACT.md`](../../CONTRACT.md) · `protocol_version: 1`.

**Версия 0.6.0** · [установка для STK Studio](STUDIO.md). Для запуска нужен настроенный секрет. Актуальный набор событий ограничен обработчиками раундов, MVP и периодическим чтением состояния. Обработчики урона, покупки, бомбы и смерти на старой сборке CS2 приводили к сбоям и остаются выключенными.

---

## Что уже есть

| Компонент | Файл | Назначение |
|-----------|------|------------|
| Plugin entry | `StkBridgePlugin.cs` | `BasePlugin` Load/Unload + CSS event handlers |
| Live state | `MatchLiveState.cs` | round/score/phase для webhook + snapshot |
| Scores | `GameScoreReader.cs` | `cs_team_manager` → `CTeam.Score` |
| Roster | `GamePlayerReader.cs` + `PlayerRoster.cs` | pawn → snapshot `players[]` |
| Config | `config.json`, `StkBridgeConfig.cs` | Platform URL, secret, match/server id, listen port |
| Webhook + HMAC | `WebhookClient.cs` | `POST …/api/v1/internal/cs2/events` + warn-логи |
| Sequence | `SequenceCounter.cs` | монотонный `sequence` per match |
| Heartbeat | `HeartbeatService.cs` | периодический `heartbeat` |
| Commands | `CommandListener.cs` | `POST /v1/commands`; `SetPlayerAllowlist` хранит набор |
| RCON | `StkBridgePlugin.Rcon.cs` | `stk_matchid` и др. — только консоль dedicated / RCON |
| Allowlist kick | `PlayerAllowlist.cs` + plugin | connect / apply: кик «нет в составе матча» |

---

## Recon / P2 hooks (ссылки, без выдуманных API)

Полная карта: **[TZ009-RECON.md](../../../../workers/developer/notes/TZ009-RECON.md)**.

| Тема | Ссылка |
|------|--------|
| CSS game events | https://docs.cssharp.dev/docs/features/game-events.html |
| CSS event handlers example | https://docs.cssharp.dev/examples/WithGameEventHandlers.html |
| `EventRoundStart` / `EventRoundEnd` | https://docs.cssharp.dev/api/CounterStrikeSharp.API.Core.EventRoundStart.html · [EventRoundEnd](https://docs.cssharp.dev/api/CounterStrikeSharp.API.Core.EventRoundEnd.html) |
| Hello World plugin | https://docs.cssharp.dev/docs/guides/hello-world-plugin.html |
| CSS GitHub / NuGet | https://github.com/roflmuffin/CounterStrikeSharp · https://www.nuget.org/packages/CounterStrikeSharp.API |
| MatchZy HTTP events | https://shobhit-pathak.github.io/MatchZy/events_and_forwards/ |
| MatchZy event catalog | https://shobhit-pathak.github.io/MatchZy/events.html |
| MatchZy Events.cs | https://github.com/shobhit-pathak/MatchZy/blob/main/Events.cs |

**GATE events (минимум):** `heartbeat` + `round_start` + `round_end` — **подключены в 0.2.0** (CSS primary).

**Сборка:** target **net8.0** + NuGet `CounterStrikeSharp.API` **1.0.340** (совместимо с SDK 8). На DS стоит CSS **1.0.371** (runtime net10) — плагин грузится через `RollForward`. NuGet 1.0.371 требует net10 SDK — не поднимаем без решения TL.

После установки проверьте версию 0.6.0 и выполните `stk_status` в серверной консоли.

**P2 alt (не использован):** MatchZy `matchzy_remote_log_url` → адаптер в Bridge.

---

## Сборка и publish

```bash
cd infra/game-server/plugins/STK.Bridge
dotnet restore
dotnet build -c Release

# Артефакты → папка плагина на CS2DS:
#   .../game/csgo/addons/counterstrikesharp/plugins/STK.Bridge/
# Скопировать: STK.Bridge.dll, STK.Bridge.deps.json, STK.Bridge.runtimeconfig.json. Конфигурацию создайте на сервере.
```

Имя папки плагина = имя DLL (`STK.Bridge`), как в [CSS Hello World](https://docs.cssharp.dev/docs/guides/hello-world-plugin.html).

`config.json` — рядом с DLL; секреты только на VPS, не коммитить прод-значения.

---

## Команды консоли / RCON

Только **окно dedicated** или **RCON**. В чат и в консоль игрока не работают (`SERVER_ONLY`, имена `stk_` без префикса `css_`, чтобы не было `!команда`).

Секрет webhook этими командами **не** печатается и **не** задаётся.

В консоли сервера:

```text
stk_help
stk_matchid m_live_cs2
```

С RCON (пароль — ваш `rcon_password` на DS, не в git):

```text
rcon stk_status
rcon stk_matchid m_new
```

| Команда | Что делает |
|---------|------------|
| `stk_help` | Список команд |
| `stk_status` | Матч, сервер, sequence, вайтлист, карта/счёт |
| `stk_matchid` | Показать текущий MatchId |
| `stk_matchid <id>` | Сменить матч **на ходу**, записать в `config.json`, **сбросить sequence** (новый матч на Platform). Рестарт DS не нужен |
| `stk_serverid` / `stk_serverid <id>` | То же для ServerId (sequence не трогает) |
| `stk_reload` | Перечитать `config.json` (URL, секрет, матч). Порт HTTP-команд Bridge меняется только с рестартом процесса |
| `stk_heartbeat` | Сразу отправить heartbeat на Platform |
| `stk_allowlist` | Показать SteamID в составе |
| `stk_allowlist_add <steamid64>` | Добавить в состав и включить кик чужих |
| `stk_allowlist_remove <steamid64>` | Убрать из состава |
| `stk_allowlist_open` | Выключить кик (открытый сервер) |
| `stk_allowlist_clear` | Очистить состав и выключить кик |
| `stk_allowlist_kick` | Кикнуть кто уже зашёл, но не в составе |

Смена матча: сначала `assign-server` / `start-live` на Platform, потом `stk_matchid` на DS. Иначе события уйдут в несуществующий матч.

Id: латиница, цифры, `_`, `-`, до 64 символов (как `m_live` и UUID).

---

## BUILD (owner Windows DS)

```text
Версия 0.6.0 передаёт состояние таймера через heartbeat при включённом ReadBombTimer.
Install (full stack): scripts/install-local-cs2-plugins.ps1
Bridge-only: dotnet build -c Release → copy DLL/deps/pdb (сохранить config.json)
```

### Checklist на VPS / build machine владельца

1. Установить [.NET 8 SDK](https://dotnet.microsoft.com/download/dotnet/8.0) (или SDK, совместимый с CSS на сервере).
2. `dotnet --version` → записать в WORKLOG.
3. `cd infra/game-server/plugins/STK.Bridge && dotnet restore && dotnet build -c Release`.
4. Если NuGet `CounterStrikeSharp.API` Version в csproj устарел — `dotnet add package CounterStrikeSharp.API` (актуальная версия с nuget.org).
5. Скопировать output в `addons/counterstrikesharp/plugins/STK.Bridge/`.
6. Открыть firewall / `netsh http add urlacl` при необходимости для `CommandListenPort`.
7. Зарегистрировать сервер в Platform (`POST /api/v1/game-servers` + assign) с `endpoint_url=http://<cs2-host>:<CommandListenPort>`.

Пока blocker: **Fake Game Server** (`tools/fake-cs2/`) остаётся primary для GATE.

---

## Конфиг ↔ CONTRACT

| Поле config | Контракт |
|-------------|----------|
| `PlatformUrl` + `EventsPath` | `POST /api/v1/internal/cs2/events` |
| `WebhookSecret` | HMAC `X-STK-Signature` |
| `MatchId` / `ServerId` | поля event/command |
| `ProtocolVersion` | `X-STK-Protocol-Version` / heartbeat payload |
| `CommandListenPort` | HTTP commands как у Fake |

---

## Не в scope / дальше

- Side-effect Pause/Resume на CS2 → P3
- Live start без Fake → P3
- Fork MatchZy (F1)
- Overlay / RCON из application layer
