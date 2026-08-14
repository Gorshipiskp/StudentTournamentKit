using System.Net;
using System.Text;
using System.Text.Json;

namespace STK.Bridge;

/// <summary>
/// HTTP command listener stub — CONTRACT §4 (POST /v1/commands).
/// Allowed types: LoadMatch, PauseMatch, ResumeMatch, ForfeitMatch, GetSnapshot, SetPlayerAllowlist.
/// Real CS2 side-effects for Pause/Load/Forfeit still stub. SetPlayerAllowlist stores the set;
/// kick on connect lives in the plugin (not raw RCON from Platform).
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
    };

    private readonly StkBridgeConfig _config;
    private readonly SequenceCounter _sequence;
    private readonly MatchLiveState _live;
    private readonly Dictionary<string, JsonElement> _acks = new();
    private HttpListener? _listener;
    private CancellationTokenSource? _cts;
    private Task? _loop;

    /// <summary>Fired after a successful SetPlayerAllowlist (plugin kicks who is already in).</summary>
    public Action? AfterAllowlistApplied { get; set; }

    public CommandListener(StkBridgeConfig config, SequenceCounter sequence, MatchLiveState live)
    {
        _config = config;
        _sequence = sequence;
        _live = live;
    }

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
            }
            catch (Exception)
            {
                break;
            }

            _ = Task.Run(() => HandleAsync(ctx), ct);
        }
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
                    match_id = _config.MatchId,
                    server_id = _config.ServerId,
                    last_sequence = _sequence.Current,
                }).ConfigureAwait(false);
                return;
            }

            if (ctx.Request.HttpMethod == "GET" && path == "/v1/snapshot")
            {
                await WriteJsonAsync(ctx.Response, 200, BuildStubSnapshot()).ConfigureAwait(false);
                return;
            }

            if (ctx.Request.HttpMethod == "POST" && path == "/v1/commands")
            {
                using var reader = new StreamReader(ctx.Request.InputStream, ctx.Request.ContentEncoding);
                var body = await reader.ReadToEndAsync().ConfigureAwait(false);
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

                if (_acks.TryGetValue(commandId, out var prev))
                {
                    await WriteJsonAsync(ctx.Response, 200, new
                    {
                        command_id = commandId,
                        type,
                        status = "duplicate",
                        timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
                        error = (string?)null,
                        result = prev,
                    }).ConfigureAwait(false);
                    return;
                }

                // LoadMatch must not clear the allowlist (P2 / F3).
                object? result;
                string status = "confirmed";
                string? error = null;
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
                else if (type == "LoadMatch")
                {
                    result = new
                    {
                        stub = true,
                        applied = false,
                        note = "CS2 side-effect not wired (skeleton)",
                        allowlist_preserved = true,
                    };
                }
                else
                {
                    result = new { stub = true, applied = false, note = "CS2 side-effect not wired (skeleton)" };
                }

                JsonElement resultJson;
                if (result is null)
                    resultJson = JsonDocument.Parse("null").RootElement.Clone();
                else
                    resultJson = JsonSerializer.SerializeToElement(result);
                _acks[commandId] = resultJson;

                await WriteJsonAsync(ctx.Response, 200, new
                {
                    command_id = commandId,
                    type,
                    status,
                    timestamp = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
                    error,
                    result,
                }).ConfigureAwait(false);

                if (status == "confirmed" && type == "SetPlayerAllowlist")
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

    private object BuildStubSnapshot()
    {
        // Always refresh from live CS2 before GetSnapshot (warmup resets round to 0).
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
