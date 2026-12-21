using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;
using CounterStrikeSharp.API.Modules.Entities;
using CounterStrikeSharp.API.Modules.Utils;
using Microsoft.Extensions.Logging;

namespace STK.Bridge;

/// <summary>
/// STK.Bridge — thin CounterStrikeSharp layer (ADR-023 / F1).
/// CSS game events → CONTRACT webhooks. Docs: https://docs.cssharp.dev/docs/features/game-events.html
/// </summary>
public sealed partial class StkBridgePlugin : BasePlugin
{
    public override string ModuleName => "STK.Bridge";
    public override string ModuleVersion => "0.6.0";
    public override string ModuleAuthor => "StudentTournamentKit";
    public override string ModuleDescription =>
        "Platform bridge: normalized webhooks, commands, heartbeat (CONTRACT protocol_version=1)";

    private readonly bool _botTest = Environment.GetEnvironmentVariable("STK_BOT_TEST") == "1";
    private StkBridgeConfig _config = new();
    private SequenceCounter _sequence = new();
    private MatchLiveState _live = new();
    private WebhookClient? _webhooks;
    private HeartbeatService? _heartbeat;
    private CommandListener? _commands;
    private CancellationTokenSource? _heartbeatCts;
    private int _loadoutPushBusy;
    private bool _bombActive;
    private string _phase = "live";
    private object? _roster;

    public override void Load(bool hotReload)
    {
        _config = LoadConfig();
        if (!_config.IsConfigured())
            throw new InvalidOperationException("STK.Bridge: check server ID, URL and a shared secret of at least 24 characters.");
        _config.BridgeVersion = ModuleVersion;
        var seqPath = _botTest ? null : Path.Combine(ModuleDirectory, "sequence.txt");
        _sequence = new SequenceCounter(persistPath: seqPath);
        _live = new MatchLiveState();
        var allowPath = Path.Combine(ModuleDirectory, "allowlist.json");
        if (!_botTest) _live.Allowlist.BindStore(allowPath);
        var allowLoad = _live.Allowlist.LoadStore();
        var ackPath = _botTest ? null : Path.Combine(ModuleDirectory, "command-acks.json");
        var ackStore = new CommandAckStore(ackPath);
        _webhooks = new WebhookClient(_config, _sequence, Logger);
        _heartbeat = new HeartbeatService(_webhooks, _config);
        _commands = new CommandListener(_config, _sequence, _live, Logger, ackStore)
        {
            AfterAllowlistApplied = KickUnauthorizedConnected,
            AssemblyVersion = ModuleVersion,
            RunConsole = QueueConsole,
            MoveSpectators = QueueSpectators,
        };
        if (allowLoad == PlayerAllowlist.LoadResult.Corrupt)
            Logger.LogWarning("allowlist.json is unreadable; newcomers stay out, players already in are not kicked");
        if (ackStore.Loaded == CommandAckStore.LoadResult.Corrupt)
            Logger.LogWarning("command-acks.json is unreadable; confirmed commands from before this start can run once more");

        Logger.LogInformation(
            "STK.Bridge loading match_id={MatchId} server_id={ServerId} platform={Platform} protocol={Protocol} version={Version} last_sequence={Seq}",
            _config.MatchId,
            _config.ServerId,
            _config.PlatformUrl,
            _config.ProtocolVersion,
            ModuleVersion,
            _sequence.Current);

        try
        {
            _commands.Start();
            Logger.LogInformation(
                "Command listener on {Host}:{Port} (POST /v1/commands)",
                _config.CommandListenHost,
                _config.CommandListenPort);
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "Command listener failed to start (firewall / URL ACL?). Stub continues.");
        }

        // Hurt, pickup, bomb, and death hooks abort this game build inside the runtime.
        RegisterEventHandler<EventRoundStart>(OnRoundStart);
        RegisterEventHandler<EventRoundEnd>(OnRoundEnd);
        RegisterEventHandler<EventRoundMvp>(OnRoundMvp);
        RegisterListener<Listeners.OnClientAuthorized>(OnClientAuthorized);
        RegisterListener<Listeners.OnMapStart>(OnMapStart);
        Logger.LogInformation(
            "Registered CSS handlers: RoundStart/End/Mvp, OnClientAuthorized, OnMapStart");
        Logger.LogInformation("RCON/console: stk_help · stk_matchid · stk_status (SERVER_ONLY, not chat)");

        _heartbeatCts = new CancellationTokenSource();
        _ = RunHeartbeatLoopAsync(_heartbeatCts.Token);
    }

    public override void Unload(bool hotReload)
    {
        _heartbeatCts?.Cancel();
        _heartbeatCts?.Dispose();
        if (_commands is not null)
        {
            _commands.DisposeAsync().AsTask().GetAwaiter().GetResult();
        }

        Logger.LogInformation("STK.Bridge unloaded");
    }

    private void OnMapStart(string mapName)
    {
        if (_commands?.ConsumeMapHold() != true)
            return;
        Logger.LogInformation("Holding the new map {Map}", mapName);
        QueueConsole("mp_pause_match");
    }

    private HookResult OnRoundStart(EventRoundStart @event, GameEventInfo info)
    {
        try
        {
            var (scoreA, scoreB) = GameScoreReader.ReadCtTScores();
            var map = GameScoreReader.CurrentMap();
            var warmup = GameScoreReader.IsWarmup();
            var phase = warmup ? "warmup" : GameScoreReader.DisplayPhase();
            var round = GameScoreReader.DisplayRound(scoreA, scoreB);
            _live.Observe(round, scoreA, scoreB, phase, map);
            _live.ClearRoundKills();
            _live.ClearPlant();
            RefreshPlayers();

            // Only skip spammy warmup RoundStart. Never block live rounds.
            if (warmup)
            {
                Logger.LogDebug("skip round_start webhook (warmup)");
                return HookResult.Continue;
            }

            var payload = _live.RoundStartPayload();
            Logger.LogInformation("emit round_start round={Round} phase={Phase}", round, phase);
            _ = EmitFireAndForgetAsync("round_start", payload);
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "round_start handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnRoundEnd(EventRoundEnd @event, GameEventInfo info)
    {
        try
        {
            var (scoreA, scoreB) = GameScoreReader.ReadCtTScores();
            var map = GameScoreReader.CurrentMap();
            var winnerSide = PlayerRoster.SideFromTeamNum(@event.Winner);
            var winnerLabel = winnerSide ?? @event.Winner.ToString();

            // Always emit round_end (score + overlay FX). Warmup only zeros the round number.
            var warmup = GameScoreReader.IsWarmup();
            var phase = warmup ? "warmup" : GameScoreReader.DisplayPhase(atRoundEnd: true);
            var round = GameScoreReader.DisplayRound(scoreA, scoreB, atRoundEnd: true);
            _live.Observe(round, scoreA, scoreB, phase, map, winnerSide);
            _live.ClearPlant();
            RefreshPlayers();

            Server.NextFrame(() =>
            {
                try
                {
                    var payload = _live.RoundEndPayload();
                    Logger.LogInformation(
                        "emit round_end round={Round} score_a={A} score_b={B} winner={Winner} warmup={Warmup}",
                        round,
                        scoreA,
                        scoreB,
                        winnerLabel,
                        warmup);
                    _ = EmitFireAndForgetAsync("round_end", payload);
                    _live.ClearMvp();
                }
                catch (Exception ex)
                {
                    Logger.LogWarning(ex, "round_end emit failed");
                }
            });
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "round_end handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnRoundMvp(EventRoundMvp @event, GameEventInfo info)
    {
        try
        {
            var player = @event.Userid;
            if (player is null || !player.IsValid)
                return HookResult.Continue;
            var steam = player.AuthorizedSteamID?.SteamId64.ToString();
            var name = player.PlayerName ?? "";
            _live.ObserveMvp(steam, name, "лучший в раунде");
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "round_mvp handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnBombPlanted(EventBombPlanted @event, GameEventInfo info)
    {
        try
        {
            var site = @event.Site;
            var payload = _live.BombPlantedPayload(site);
            Logger.LogInformation("emit bomb_planted site={Site}", site);
            _ = EmitFireAndForgetAsync("bomb_planted", payload);
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "bomb_planted handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnBombBeginDefuse(EventBombBegindefuse @event, GameEventInfo info)
    {
        try
        {
            var payload = _live.BombDefuseStartPayload(@event.Haskit);
            Logger.LogInformation("emit bomb_defuse_start has_kit={Kit}", @event.Haskit);
            _ = EmitFireAndForgetAsync("bomb_defuse_start", payload);
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "bomb_defuse_start handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnBombAbortDefuse(EventBombAbortdefuse @event, GameEventInfo info)
    {
        try
        {
            var payload = _live.BombDefuseAbortPayload();
            Logger.LogInformation("emit bomb_defuse_abort");
            _ = EmitFireAndForgetAsync("bomb_defuse_abort", payload);
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "bomb_defuse_abort handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnBombDefused(EventBombDefused @event, GameEventInfo info)
    {
        try
        {
            var payload = MatchLiveState.BombSitePayload(@event.Site);
            Logger.LogInformation("emit bomb_defused site={Site}", @event.Site);
            _live.ClearPlant();
            _ = EmitFireAndForgetAsync("bomb_defused", payload);
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "bomb_defused handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnBombExploded(EventBombExploded @event, GameEventInfo info)
    {
        try
        {
            var payload = MatchLiveState.BombSitePayload(@event.Site);
            Logger.LogInformation("emit bomb_exploded site={Site}", @event.Site);
            _live.ClearPlant();
            _ = EmitFireAndForgetAsync("bomb_exploded", payload);
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "bomb_exploded handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnPlayerDeath(EventPlayerDeath @event, GameEventInfo info)
    {
        try
        {
            var victim = Identity(@event.Userid);
            var attackerCtrl = @event.Attacker;
            var attacker = Identity(attackerCtrl);
            var teamKill = attacker.Side is not null && attacker.Side == victim.Side && attacker.Steam != victim.Steam;
            var suicide = attackerCtrl is null || !attackerCtrl.IsValid || attacker.Steam == victim.Steam;
            var killKey = suicide || teamKill ? null : (attacker.Steam ?? attacker.Name);
            var kills = killKey is null ? 0 : _live.NoteRoundKill(killKey);
            var weapon = PlayerRoster.NormalizeWeapon(@event.Weapon);
            Server.NextFrame(() =>
            {
                try
                {
                    RefreshPlayers();
                    var payload = _live.PlayerDeathPayload(
                        victim.Steam,
                        victim.Name,
                        victim.Side,
                        suicide ? null : attacker.Steam,
                        suicide ? "" : attacker.Name,
                        suicide ? null : attacker.Side,
                        weapon,
                        @event.Headshot,
                        kills);
                    Logger.LogInformation(
                        "emit player_death victim={Victim} attacker={Attacker} hs={Hs} kills={Kills}",
                        victim.Name,
                        attacker.Name,
                        @event.Headshot,
                        kills);
                    _ = EmitFireAndForgetAsync("player_death", payload);
                }
                catch (Exception ex)
                {
                    Logger.LogWarning(ex, "player_death emit failed");
                }
            });
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "player_death handler failed");
        }

        return HookResult.Continue;
    }

    private HookResult OnPlayerHurt(EventPlayerHurt @event, GameEventInfo info)
    {
        try
        {
            if (@event.DmgHealth > 0)
                SchedulePlayersPush();
        }
        catch (Exception ex)
        {
            Logger.LogDebug(ex, "player_hurt handler failed");
        }

        return HookResult.Continue;
    }

    private readonly record struct PlayerId(string? Steam, string Name, string? Side);

    private static PlayerId Identity(CCSPlayerController? player)
    {
        if (player is null || !player.IsValid)
            return new PlayerId(null, "", null);
        var steam = player.AuthorizedSteamID?.SteamId64.ToString();
        if (steam == "0")
            steam = null;
        var name = (player.PlayerName ?? "").Trim();
        return new PlayerId(steam, name, PlayerRoster.SideFromTeamNum(player.TeamNum));
    }

    private HookResult OnItemPickup(EventItemPickup @event, GameEventInfo info)
    {
        SchedulePlayersPush();
        return HookResult.Continue;
    }

    private HookResult OnItemPurchase(EventItemPurchase @event, GameEventInfo info)
    {
        SchedulePlayersPush();
        return HookResult.Continue;
    }

    private void SchedulePlayersPush()
    {
        if (Interlocked.CompareExchange(ref _loadoutPushBusy, 1, 0) != 0)
            return;
        _ = PushPlayersSoonAsync();
    }

    private async Task PushPlayersSoonAsync()
    {
        try
        {
            await Task.Delay(180).ConfigureAwait(false);
            Server.NextFrame(EmitPlayersHeartbeat);
        }
        catch (Exception ex)
        {
            Interlocked.Exchange(ref _loadoutPushBusy, 0);
            Logger.LogDebug(ex, "loadout push schedule failed");
        }
    }

    private void EmitPlayersHeartbeat()
    {
        try
        {
            var rows = GamePlayerReader.Read(_config.ReadPlayerDetails);
            _live.ObservePlayers(rows);
            if (_heartbeat is not null)
                _ = _heartbeat.SendOnceAsync(rows);
        }
        catch (Exception ex)
        {
            Logger.LogDebug(ex, "loadout heartbeat failed");
        }
        finally
        {
            Interlocked.Exchange(ref _loadoutPushBusy, 0);
        }
    }

    private void RefreshPlayers()
    {
        try
        {
            _live.ObservePlayers(GamePlayerReader.Read(_config.ReadPlayerDetails));
        }
        catch (Exception ex)
        {
            Logger.LogDebug(ex, "roster read failed");
        }
    }

    private void OnClientAuthorized(int playerSlot, SteamID steamId)
    {
        var id64 = steamId.SteamId64.ToString();
        Server.NextFrame(() =>
        {
            try
            {
                var player = Utilities.GetPlayerFromSlot(playerSlot);
                if (player is null || !player.IsValid)
                    return;
                if (!_live.Allowlist.ShouldKickConnecting(player.IsBot, isHltv: false, id64))
                    return;
                KickPlayer(player, id64);
            }
            catch (Exception ex)
            {
                Logger.LogWarning(ex, "allowlist connect check failed");
            }
        });
    }

    private void KickUnauthorizedConnected()
    {
        Server.NextFrame(() =>
        {
            try
            {
                foreach (var player in Utilities.GetPlayers())
                {
                    if (player is null || !player.IsValid)
                        continue;
                    var id64 = player.AuthorizedSteamID?.SteamId64.ToString();
                    if (!_live.Allowlist.ShouldKickConnecting(player.IsBot, isHltv: false, id64))
                        continue;
                    KickPlayer(player, id64);
                }
            }
            catch (Exception ex)
            {
                Logger.LogWarning(ex, "allowlist sweep failed");
            }
        });
    }

    private void KickPlayer(CCSPlayerController player, string? steamId64)
    {
        if (player.UserId is not int uid)
            return;
        Logger.LogInformation("kick not in match roster steam={Steam} userid={UserId}", steamId64, uid);
        Server.ExecuteCommand($"kickid {uid} \"{PlayerAllowlist.KickMessage}\"");
    }

    private bool QueueSpectators(IReadOnlyList<string> steamIds)
    {
        if (steamIds.Count == 0)
            return false;
        foreach (var id in steamIds)
        {
            if (string.IsNullOrWhiteSpace(id))
                return false;
        }
        var wanted = new HashSet<string>(steamIds);
        if (wanted.Count != steamIds.Count)
            return false;
        var done = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        try
        {
            Server.NextFrame(() =>
            {
                try
                {
                    done.TrySetResult(MoveWantedToSpectator(wanted));
                }
                catch (Exception ex)
                {
                    Logger.LogWarning(ex, "move to spectator failed");
                    done.TrySetResult(false);
                }
            });
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "move to spectator was not queued");
            return false;
        }

        return done.Task.Wait(TimeSpan.FromSeconds(2)) && done.Task.Result;
    }

    private bool MoveWantedToSpectator(HashSet<string> wanted)
    {
        var moved = 0;
        foreach (var player in Utilities.GetPlayers())
        {
            if (player is null || !player.IsValid || player.IsBot)
                continue;
            var id64 = player.AuthorizedSteamID?.SteamId64.ToString();
            if (id64 is null || !wanted.Contains(id64))
                continue;
            if (player.Team != CsTeam.Spectator)
                player.SwitchTeam(CsTeam.Spectator);
            moved++;
        }

        if (moved != wanted.Count)
        {
            Logger.LogWarning("spectator move found {Found} of {Wanted}", moved, wanted.Count);
            return false;
        }

        return true;
    }

    private bool QueueConsole(string command)
    {
        try
        {
            Server.NextFrame(() =>
            {
                try
                {
                    Server.ExecuteCommand(command);
                }
                catch (Exception ex)
                {
                    Logger.LogWarning(ex, "console command failed");
                }
            });
            return true;
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "console queue failed");
            return false;
        }
    }

    private async Task EmitFireAndForgetAsync(string type, object payload)
    {
        if (_webhooks is null)
            return;
        try
        {
            await _webhooks.EmitAsync(type, payload).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            Logger.LogDebug(ex, "emit {Type} swallowed", type);
        }
    }

    private async Task RunHeartbeatLoopAsync(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            try
            {
                if (_heartbeat is not null)
                {
                    var gate = new TaskCompletionSource<object?>(TaskCreationOptions.RunContinuationsAsynchronously);
                    Server.NextFrame(() =>
                    {
                        try
                        {
                            if (ct.IsCancellationRequested) { gate.TrySetCanceled(ct); return; }
                            RememberLiveState();
                            _ = SendStudioHeartbeat(ct);
                            gate.TrySetResult(_roster);
                        }
                        catch (Exception ex)
                        {
                            Logger.LogDebug(ex, "heartbeat roster read failed");
                            gate.TrySetResult(null);
                        }
                    });
                    // Never build up duplicate callbacks while a map is stalled.
                    await gate.Task.WaitAsync(ct).ConfigureAwait(false);
                }
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                Logger.LogDebug(ex, "heartbeat emit failed (best-effort)");
            }

            try
            {
                await Task.Delay(NextHeartbeatDelay(), ct).ConfigureAwait(false);
            }
            catch (OperationCanceledException)
            {
                break;
            }
        }
    }

    // Read engine properties exclusively on the game thread. Missing data is unknown.
    private Task SendStudioHeartbeat(CancellationToken ct)
    {
        var paused = GameScoreReader.IsPaused();
        _live.ObservePause(paused);
        var bomb = _config.ReadBombTimer ? BombClock.Read() : null;
        _bombActive = bomb?.active == true;
        return _heartbeat!.SendOnceAsync(_roster, ct, GameScoreReader.CurrentMap(),
            _phase, paused,
            _live.Allowlist.Applied ? _live.Allowlist.SteamIds : [], bomb);
    }

    private void RememberLiveState()
    {
        var (scoreA, scoreB) = GameScoreReader.ReadCtTScores();
        var map = GameScoreReader.CurrentMap();
        var phase = GameScoreReader.DisplayPhase();
        var round = GameScoreReader.DisplayRound(scoreA, scoreB);
        _live.Observe(round, scoreA, scoreB, phase, map);
        _phase = phase;
        var rows = GamePlayerReader.Read(_config.ReadPlayerDetails);
        _roster = rows;
        _live.ObservePlayers(rows);
    }

    private TimeSpan NextHeartbeatDelay()
    {
        if (_bombActive || _phase is "freeze" or "buy")
            return TimeSpan.FromSeconds(1);

        return TimeSpan.FromSeconds(Math.Clamp(_config.HeartbeatIntervalSeconds, 2, 5));
    }

    private StkBridgeConfig LoadConfig()
    {
        try
        {
            if (_botTest)
                return new StkBridgeConfig
                {
                    PlatformUrl = "http://127.0.0.1:18787",
                    ServerId = "local_lab",
                    MatchId = "fa12300000000001",
                    WebhookSecret = Environment.GetEnvironmentVariable("STK_BOT_SECRET") ?? "",
                    CommandListenPort = 27199,
                    HeartbeatIntervalSeconds = 2,
                    ReadPlayerDetails = true,
                };
            var path = ConfigFilePath;
            if (!File.Exists(path))
            {
                Logger.LogWarning("config.json not found at {Path}; using defaults", path);
                return new StkBridgeConfig();
            }

            var json = File.ReadAllText(path);
            var cfg = System.Text.Json.JsonSerializer.Deserialize<StkBridgeConfig>(json);
            var options = cfg ?? new StkBridgeConfig();
            var secret = Environment.GetEnvironmentVariable("STUDIO_BRIDGE_SECRET");
            if (!string.IsNullOrWhiteSpace(secret)) options.WebhookSecret = secret.Trim();
            return options;
        }
        catch (Exception ex)
        {
            Logger.LogWarning(ex, "Failed to load config.json; using defaults");
            return new StkBridgeConfig();
        }
    }
}
