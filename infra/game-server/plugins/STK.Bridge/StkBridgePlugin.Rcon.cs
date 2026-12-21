using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Core.Attributes.Registration;
using CounterStrikeSharp.API.Modules.Commands;
using Microsoft.Extensions.Logging;

namespace STK.Bridge;

/// <summary>
/// Operator commands: dedicated console and RCON only (not chat, not player console).
/// Names use stk_ so CSS does not bind them as !chat aliases (css_ prefix would).
/// </summary>
public sealed partial class StkBridgePlugin
{
    private string ConfigFilePath => Path.Combine(ModuleDirectory, "config.json");

    [ConsoleCommand("stk_help", "Список команд STK.Bridge (только консоль сервера / RCON)")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdHelp(CCSPlayerController? caller, CommandInfo info)
    {
        foreach (var line in HelpLines())
            info.ReplyToCommand(line);
    }

    [ConsoleCommand("stk_status", "Текущий матч, сервер, sequence, вайтлист, счёт")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdStatus(CCSPlayerController? caller, CommandInfo info)
    {
        foreach (var line in StatusLines())
            info.ReplyToCommand(line);
    }

    [ConsoleCommand("stk_matchid", "Показать или сменить MatchId без рестарта (сбрасывает sequence)")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdMatchId(CCSPlayerController? caller, CommandInfo info)
    {
        var arg = FirstArg(info);
        if (arg.Length == 0)
        {
            info.ReplyToCommand($"stk_matchid = {_config.MatchId}");
            return;
        }

        if (!BridgeIdentity.TryNormalizeId(arg, out var id, out var error))
        {
            info.ReplyToCommand($"stk_matchid: {error}");
            return;
        }

        var old = _config.MatchId;
        if (string.Equals(old, id, StringComparison.Ordinal))
        {
            info.ReplyToCommand($"stk_matchid уже {id}");
            return;
        }

        _config.MatchId = id;
        _sequence.Reset(0);
        PersistIdentity();
        Logger.LogInformation("stk_matchid {Old} → {New}; sequence reset", old, id);
        info.ReplyToCommand($"stk_matchid {old} → {id}; sequence сброшен (новый матч)");
        KickHeartbeat();
    }

    [ConsoleCommand("stk_serverid", "Показать или сменить ServerId без рестарта")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdServerId(CCSPlayerController? caller, CommandInfo info)
    {
        var arg = FirstArg(info);
        if (arg.Length == 0)
        {
            info.ReplyToCommand($"stk_serverid = {_config.ServerId}");
            return;
        }

        if (!BridgeIdentity.TryNormalizeId(arg, out var id, out var error))
        {
            info.ReplyToCommand($"stk_serverid: {error}");
            return;
        }

        var old = _config.ServerId;
        _config.ServerId = id;
        PersistIdentity();
        Logger.LogInformation("stk_serverid {Old} → {New}", old, id);
        info.ReplyToCommand($"stk_serverid {old} → {id}");
        KickHeartbeat();
    }

    [ConsoleCommand("stk_reload", "Перечитать config.json (матч, URL, секрет). Порт команд — только с рестартом")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdReload(CCSPlayerController? caller, CommandInfo info)
    {
        var fresh = LoadConfig();
        if (!fresh.IsConfigured())
        {
            info.ReplyToCommand("Проверьте конфигурацию. Оставлены предыдущие параметры.");
            return;
        }
        BridgeIdentity.CopyPublicFields(fresh, _config);
        Logger.LogInformation(
            "stk_reload match_id={MatchId} server_id={ServerId} platform={Platform}",
            _config.MatchId,
            _config.ServerId,
            _config.PlatformUrl);
        info.ReplyToCommand(
            $"stk_reload ok match_id={_config.MatchId} server_id={_config.ServerId} platform={_config.PlatformUrl}");
        info.ReplyToCommand("Секрет не печатается. Порт HTTP-команд без рестарта не меняется.");
        KickHeartbeat();
    }

    [ConsoleCommand("stk_heartbeat", "Отправить heartbeat на Platform сейчас")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdHeartbeat(CCSPlayerController? caller, CommandInfo info)
    {
        KickHeartbeat();
        info.ReplyToCommand("stk_heartbeat: отправил");
    }

    [ConsoleCommand("stk_allowlist", "Показать вайтлист SteamID")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdAllowlist(CCSPlayerController? caller, CommandInfo info)
    {
        var ids = _live.Allowlist.SteamIds;
        var gate = _live.Allowlist.Applied ? "закрыт (кик чужих)" : "открыт (кик выкл)";
        info.ReplyToCommand($"stk_allowlist {gate}; {ids.Length} id");
        if (ids.Length == 0)
            info.ReplyToCommand("(пусто)");
        foreach (var id in ids)
            info.ReplyToCommand(id);
    }

    [ConsoleCommand("stk_allowlist_add", "Добавить SteamID64 в вайтлист и включить кик")]
    [CommandHelper(minArgs: 1, usage: "<steamid64>", whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdAllowlistAdd(CCSPlayerController? caller, CommandInfo info)
    {
        var sid = FirstArg(info);
        var stored = _live.Allowlist.Add(sid);
        info.ReplyToCommand($"stk_allowlist_add {sid}; всего {stored.Count}; кик чужих вкл");
        KickUnauthorizedConnected();
    }

    [ConsoleCommand("stk_allowlist_remove", "Убрать SteamID64 из вайтлиста")]
    [CommandHelper(minArgs: 1, usage: "<steamid64>", whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdAllowlistRemove(CCSPlayerController? caller, CommandInfo info)
    {
        var sid = FirstArg(info);
        var stored = _live.Allowlist.Remove(sid);
        info.ReplyToCommand($"stk_allowlist_remove {sid}; осталось {stored.Count}");
        KickUnauthorizedConnected();
    }

    [ConsoleCommand("stk_allowlist_open", "Выключить кик (сервер открыт, пока снова не зададут состав)")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdAllowlistOpen(CCSPlayerController? caller, CommandInfo info)
    {
        _live.Allowlist.Open();
        info.ReplyToCommand("stk_allowlist_open: кик выкл");
    }

    [ConsoleCommand("stk_allowlist_clear", "Очистить вайтлист и выключить кик")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdAllowlistClear(CCSPlayerController? caller, CommandInfo info)
    {
        _live.Allowlist.ClearAndOpen();
        info.ReplyToCommand("stk_allowlist_clear: список пуст, кик выкл");
    }

    [ConsoleCommand("stk_allowlist_kick", "Кикнуть кто уже в игре, но не в составе")]
    [CommandHelper(whoCanExecute: CommandUsage.SERVER_ONLY)]
    public void CmdAllowlistKick(CCSPlayerController? caller, CommandInfo info)
    {
        if (!_live.Allowlist.Applied)
        {
            info.ReplyToCommand("stk_allowlist_kick: кик выкл (сначала add или команда с Platform)");
            return;
        }

        KickUnauthorizedConnected();
        info.ReplyToCommand("stk_allowlist_kick: проход по игрокам");
    }

    private static string FirstArg(CommandInfo info)
    {
        if (info.ArgCount < 2)
            return "";
        return (info.GetArg(1) ?? "").Trim();
    }

    private static IEnumerable<string> HelpLines()
    {
        yield return "STK.Bridge — только консоль dedicated или RCON (не чат):";
        yield return "  stk_help";
        yield return "  stk_status";
        yield return "  stk_matchid [id]     сменить матч на ходу, sequence с нуля";
        yield return "  stk_serverid [id]";
        yield return "  stk_reload           перечитать config.json";
        yield return "  stk_heartbeat";
        yield return "  stk_allowlist";
        yield return "  stk_allowlist_add <steamid64>";
        yield return "  stk_allowlist_remove <steamid64>";
        yield return "  stk_allowlist_open   кик выкл";
        yield return "  stk_allowlist_clear  пустой список + кик выкл";
        yield return "  stk_allowlist_kick   кикнуть лишних сейчас";
    }

    private IEnumerable<string> StatusLines()
    {
        var lines = new List<string>
        {
            $"match_id={_config.MatchId}",
            $"server_id={_config.ServerId}",
            $"platform={_config.PlatformUrl}",
            $"sequence={_sequence.Current}",
            $"allowlist={(_live.Allowlist.Applied ? "closed" : "open")} count={_live.Allowlist.SteamIds.Length}",
        };
        try
        {
            var (a, b) = GameScoreReader.ReadCtTScores();
            var map = GameScoreReader.CurrentMap() ?? "—";
            var phase = GameScoreReader.DisplayPhase();
            var round = GameScoreReader.DisplayRound(a, b);
            lines.Add($"map={map} round={round} phase={phase} score={a}:{b}");
        }
        catch
        {
            lines.Add("map=— (нет чтения игры)");
        }

        return lines;
    }

    private void PersistIdentity()
    {
        if (_botTest) return;
        try
        {
            BridgeIdentity.UpsertStringFields(
                ConfigFilePath,
                new Dictionary<string, string>
                {
                    ["MatchId"] = _config.MatchId,
                    ["ServerId"] = _config.ServerId,
                });
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "не удалось записать MatchId/ServerId в config.json");
        }
    }

    private void KickHeartbeat()
    {
        if (_heartbeat is null) return;
        RememberLiveState();
        _ = SendStudioHeartbeat(_heartbeatCts?.Token ?? CancellationToken.None);
    }
}
