using System.Net;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace STK.Bridge;

/// <summary>
/// HTTP command listener — CONTRACT §4 (POST /v1/commands).
/// Allowed types: LoadMatch, PauseMatch, ResumeMatch, ForfeitMatch, GetSnapshot, SetPlayerAllowlist, MoveToSpectator.
/// Pause, resume, load and forfeit queue one console line on the game thread.
/// SetPlayerAllowlist stores the set; kick on connect lives in the plugin.
/// LoadMatch does not clear the allowlist. hold=true pauses on the next map start, not in this line.
/// </summary>
public sealed class CommandListener : IAsyncDisposable
{
    private static readonly HashSet<string> Allowed = new(StringComparer.Ordinal)
    {
        "LoadMatch",
        "PauseMatch",
        "ResumeMatch",
        "ForfeitMatch",
        "GetSnapshot",
        "SetPlayerAllowlist",
        "MoveToSpectator",
    };

    private readonly StkBridgeConfig _config;
    private readonly SequenceCounter _sequence;
    private readonly MatchLiveState _live;
    private readonly ILogger? _logger;
    private readonly Dictionary<string, JsonElement> _acks = new();
    private readonly Queue<string> _ackOrder = new();
    private readonly CommandAckStore _ackStore;
    private readonly object _ackGate = new();
    private const int MaxCachedResults = 256;
    private HttpListener? _listener;
    private CancellationTokenSource? _cts;
    private Task? _loop;

    /// <summary>Fired after a successful SetPlayerAllowlist (plugin kicks who is already in).</summary>
    public Action? AfterAllowlistApplied { get; set; }

    /// <summary>
    /// Queues one console line on the game thread. Missing or false means the command was not accepted.
    /// </summary>
    public Func<string, bool>? RunConsole { get; set; }

    /// <summary>
    /// Moves the given Steam ids to spectator on the game thread. False means nobody was moved.
    /// </summary>
    public Func<IReadOnlyList<string>, bool>? MoveSpectators { get; set; }

    /// <summary>Version compiled into the DLL, next to the version stored in config.</summary>
    public string AssemblyVersion { get; set; } = "";

    private int _pauseOnNextMap;

    /// <summary>True once, after a load that asked to hold the new map.</summary>
    public bool ConsumeMapHold() => Interlocked.Exchange(ref _pauseOnNextMap, 0) == 1;

    public CommandListener(
        StkBridgeConfig config,
        SequenceCounter sequence,
        MatchLiveState live,
        ILogger? logger = null,
        CommandAckStore? acks = null)
    {
        _config = config;
        _sequence = sequence;
        _live = live;
        _logger = logger;
        _ackStore = acks ?? new CommandAckStore();
    }

    public CommandAckStore.LoadResult AckLoad => _ackStore.Loaded;

    public void Start()
    {
        if (_listener is not null)
            return;

        var host = string.IsNullOrWhiteSpace(_config.CommandListenHost) ? "127.0.0.1" : _config.CommandListenHost.Trim();
        // HttpListener on Windows: 0.0.0.0/+ needs URL ACL; 127.0.0.1 works for local Platform.
        if (host is "0.0.0.0" or "+" or "*")
            host = "127.0.0.1";
        var prefix = $"http://{host}:{_config.CommandListenPort}/";
        _listener = new HttpListener();
        _listener.Prefixes.Add(prefix);
        _listener.Start();
        _cts = new CancellationTokenSource();
        _loop = Task.Run(() => AcceptLoopAsync(_cts.Token));
    }

    public async ValueTask DisposeAsync()
    {
        if (_cts is not null)
        {
            await _cts.CancelAsync().ConfigureAwait(false);
            _cts.Dispose();
        }

        _listener?.Stop();
        _listener?.Close();
        if (_loop is not null)
        {
            try { await _loop.ConfigureAwait(false); }
            catch (OperationCanceledException) { }
        }
    }

    private async Task AcceptLoopAsync(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested && _listener is { IsListening: true })
        {
            HttpListenerContext ctx;
            try
            {
                ctx = await _listener.GetContextAsync().WaitAsync(ct).ConfigureAwait(false);
                _ = Task.Run(() => HandleAsync(ctx), ct);
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (ObjectDisposedException)
            {
                break;
            }
            catch (HttpListenerException) when (ct.IsCancellationRequested || _listener is not { IsListening: true })
            {
                break;
            }
            catch (Exception ex)
            {
                _logger?.LogWarning(ex, "command listener accept failed; still listening");
                try
                {
                    await Task.Delay(200, ct).ConfigureAwait(false);
                }
                catch (OperationCanceledException)
                {
                    break;
                }
            }
        }
    }

    private bool CommandAllowed(HttpListenerRequest request, byte[] body)
    {
        var remote = (request.RemoteEndPoint as IPEndPoint)?.Address;
        return CommandAuth.Allow(remote, _config.WebhookSecret, request.Headers["X-STK-Signature"], body);
    }

    private async Task HandleAsync(HttpListenerContext ctx)
    {
        var path = ctx.Request.Url?.AbsolutePath.TrimEnd('/') ?? "";
        try
        {
            if (ctx.Request.HttpMethod == "GET" && path is "/health" or "")
            {
                await WriteJsonAsync(ctx.Response, 200, new
                {
                    status = "ok",
                    role = "stk-bridge",
                    protocol_version = _config.ProtocolVersion,
                    bridge_version = _config.BridgeVersion,
                    assembly_version = string.IsNullOrEmpty(AssemblyVersion) ? _config.BridgeVersion : AssemblyVersion,
                    match_id = _config.MatchId,
                    server_id = _config.ServerId,
                    last_sequence = _sequence.Current,
                }).ConfigureAwait(false);
                return;
            }

            if (ctx.Request.HttpMethod == "GET" && path == "/v1/snapshot")
            {
                if (!CommandAllowed(ctx.Request, []))
                {
                    await WriteJsonAsync(ctx.Response, 401, new { error = "unauthorized" }).ConfigureAwait(false);
                    return;
                }
                await WriteJsonAsync(ctx.Response, 200, BuildStubSnapshot()).ConfigureAwait(false);
                return;
            }

            if (ctx.Request.HttpMethod == "POST" && path == "/v1/commands")
            {
                using var buffer = new MemoryStream();
                await ctx.Request.InputStream.CopyToAsync(buffer).ConfigureAwait(false);
                var raw = buffer.ToArray();
                if (!CommandAllowed(ctx.Request, raw))
                {
                    await WriteJsonAsync(ctx.Response, 401, new { error = "unauthorized" }).ConfigureAwait(false);
                    return;
                }
                var body = Encoding.UTF8.GetString(raw);
                using var doc = JsonDocument.Parse(string.IsNullOrWhiteSpace(body) ? "{}" : body);
                var root = doc.RootElement;
                var commandId = root.TryGetProperty("command_id", out var cidEl)
                    ? cidEl.GetString()
                    : null;
                var type = root.TryGetProperty("type", out var typeEl) ? typeEl.GetString() : null;

                if (string.IsNullOrEmpty(commandId) || string.IsNullOrEmpty(type))
                {
                    await WriteJsonAsync(ctx.Response, 400, new { error = "command_id and type required" })
                        .ConfigureAwait(false);
                    return;
                }

                if (!Allowed.Contains(type))
                {
                    await WriteJsonAsync(ctx.Response, 400, new { error = "unknown_type", allowed = Allowed.ToArray() })
                        .ConfigureAwait(false);
                    return;
                }

                JsonElement? storedAck = null;
                var alreadyConfirmed = false;
                lock (_ackGate)
                {
                    alreadyConfirmed = _ackStore.Contains(commandId) || _acks.ContainsKey(commandId);
                    if (_acks.TryGetValue(commandId, out var prev))
                        storedAck = prev;
                }
                if (alreadyConfirmed)
                {
                    await WriteJsonAsync(ctx.Response, 200, new
                    {
                        command_id = commandId,
                        type,
                        status = "duplicate",
                        timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
                        error = (string?)null,
                        result = storedAck is { } dup ? (object)dup : null,
                    }).ConfigureAwait(false);
                    return;
                }

                // LoadMatch must not clear the allowlist (P2 / F3).
                object? result;
                string status = "confirmed";
                string? error = null;
                var armHold = false;
                if (type == "GetSnapshot")
                {
                    result = new { snapshot = BuildStubSnapshot() };
                }
                else if (type == "SetPlayerAllowlist")
                {
                    if (!TryReadSteamIds(root, out var ids, out error))
                    {
                        status = "failed";
                        result = null;
                    }
                    else
                    {
                        var stored = _live.Allowlist.Replace(ids);
                        result = new { steam_ids = stored, count = stored.Count };
                    }
                }
                else if (type == "MoveToSpectator")
                {
                    if (!TryReadSteamIds(root, out var specIds, out error) || specIds.Count == 0)
                    {
                        status = "failed";
                        error ??= "steam_ids";
                        result = new { applied = false };
                    }
                    else if (MoveSpectators is null || !MoveSpectators(specIds))
                    {
                        status = "failed";
                        error = "spectators_not_moved";
                        result = new { applied = false };
                    }
                    else
                    {
                        result = new { applied = true, count = specIds.Count };
                    }
                }
                else if (type is "LoadMatch" or "PauseMatch" or "ResumeMatch" or "ForfeitMatch")
                {
                    if (!GameConsole.TryBuild(type, ReadMap(root), ReadWorkshop(root), out var command, out var buildError))
                    {
                        status = "failed";
                        error = buildError;
                        result = new { applied = false };
                    }
                    else if (!TryQueue(command))
                    {
                        status = "failed";
                        error = "console_not_wired";
                        result = new { applied = false };
                    }
                    else
                    {
                        armHold = type == "LoadMatch" && ReadHold(root);
                        result = new
                        {
                            applied = true,
                            queued = true,
                            allowlist_preserved = type == "LoadMatch",
                        };
                    }
                }
                else
                {
                    status = "failed";
                    error = "unknown_type";
                    result = null;
                }

                JsonElement resultJson;
                if (result is null)
                    resultJson = JsonDocument.Parse("null").RootElement.Clone();
                else
                    resultJson = JsonSerializer.SerializeToElement(result);

                var fireAllowlist = false;
                JsonElement? racedAck = null;
                lock (_ackGate)
                {
                    if (status == "confirmed")
                    {
                        // Only console lines must not run twice. A snapshot is a read:
                        // remembering it would answer the retry with an empty body.
                        var durable = type is "LoadMatch" or "PauseMatch" or "ResumeMatch" or "ForfeitMatch" or "MoveToSpectator";
                        if (durable && !_ackStore.TryRemember(commandId, out _))
                        {
                            racedAck = _acks.TryGetValue(commandId, out var raced)
                                ? raced
                                : JsonDocument.Parse("null").RootElement.Clone();
                        }
                        else
                        {
                            _acks[commandId] = resultJson;
                            _ackOrder.Enqueue(commandId);
                            while (_ackOrder.Count > MaxCachedResults)
                            {
                                var old = _ackOrder.Dequeue();
                                if (old != commandId)
                                    _acks.Remove(old);
                            }
                            fireAllowlist = type == "SetPlayerAllowlist";
                            if (armHold)
                                Interlocked.Exchange(ref _pauseOnNextMap, 1);
                        }
                    }
                }
                if (racedAck is { } lost)
                {
                    await WriteJsonAsync(ctx.Response, 200, new
                    {
                        command_id = commandId,
                        type,
                        status = "duplicate",
                        timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
                        error = (string?)null,
                        result = lost,
                    }).ConfigureAwait(false);
                    return;
                }

                await WriteJsonAsync(ctx.Response, 200, new
                {
                    command_id = commandId,
                    type,
                    status,
                    timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
                    error,
                    result,
                }).ConfigureAwait(false);

                if (fireAllowlist)
                    AfterAllowlistApplied?.Invoke();
                return;
            }

            await WriteJsonAsync(ctx.Response, 404, new { error = "not_found", path }).ConfigureAwait(false);
        }
        catch (Exception ex)
        {
            try
            {
                await WriteJsonAsync(ctx.Response, 500, new { error = ex.Message }).ConfigureAwait(false);
            }
            catch
            {
                // ignore
            }
        }
    }

    private bool TryQueue(string command)
    {
        var queue = RunConsole;
        if (queue is null)
            return false;
        try
        {
            return queue(command);
        }
        catch
        {
            return false;
        }
    }

    private static bool ReadHold(JsonElement root)
    {
        if (root.TryGetProperty("payload", out var payload)
            && payload.ValueKind == JsonValueKind.Object
            && payload.TryGetProperty("hold", out var inner)
            && inner.ValueKind == JsonValueKind.True)
            return true;
        return root.TryGetProperty("hold", out var top) && top.ValueKind == JsonValueKind.True;
    }

    private static string? ReadMap(JsonElement root) => ReadPayloadString(root, "map");

    private static string? ReadWorkshop(JsonElement root) => ReadPayloadString(root, "workshop_id");

    private static string? ReadPayloadString(JsonElement root, string key)
    {
        if (root.TryGetProperty("payload", out var payload)
            && payload.ValueKind == JsonValueKind.Object
            && payload.TryGetProperty(key, out var inner)
            && inner.ValueKind == JsonValueKind.String)
            return inner.GetString();
        if (root.TryGetProperty(key, out var top) && top.ValueKind == JsonValueKind.String)
            return top.GetString();
        return null;
    }

    private object BuildStubSnapshot()
    {
        // HTTP thread. Entity reads happen on the server tick, or we keep the last roster.
        GameThread.Run(() =>
        {
            var (scoreA, scoreB) = GameScoreReader.ReadCtTScores();
            var map = GameScoreReader.CurrentMap();
            var phase = GameScoreReader.DisplayPhase();
            var round = GameScoreReader.DisplayRound(scoreA, scoreB);
            _live.Observe(round, scoreA, scoreB, phase, map);
            try
            {
                _live.ObservePlayers(GamePlayerReader.Read());
            }
            catch
            {
                // keep last roster
            }
        }, TimeSpan.FromMilliseconds(500));
        return _live.Snapshot(_config.MatchId, _config.ServerId, _sequence.Current);
    }

    private static bool TryReadSteamIds(JsonElement root, out List<string> ids, out string? error)
    {
        ids = [];
        error = null;
        if (!root.TryGetProperty("payload", out var payload) || payload.ValueKind != JsonValueKind.Object)
        {
            error = "steam_ids must be a list";
            return false;
        }

        if (!payload.TryGetProperty("steam_ids", out var el) || el.ValueKind != JsonValueKind.Array)
        {
            error = "steam_ids must be a list";
            return false;
        }

        foreach (var item in el.EnumerateArray())
        {
            if (item.ValueKind != JsonValueKind.String)
            {
                error = "steam_ids must be strings";
                ids = [];
                return false;
            }

            ids.Add(item.GetString() ?? "");
        }

        return true;
    }

    private static async Task WriteJsonAsync(HttpListenerResponse response, int code, object payload)
    {
        var bytes = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(payload));
        response.StatusCode = code;
        response.ContentType = "application/json";
        response.ContentLength64 = bytes.Length;
        await response.OutputStream.WriteAsync(bytes).ConfigureAwait(false);
        response.OutputStream.Close();
    }
}
