using System.Text.Json;
using Xunit;

namespace STK.Bridge.Tests;

public sealed class CommandAckTests : IDisposable
{
    private readonly string _dir = Path.Combine(Path.GetTempPath(), "stk-acks-" + Guid.NewGuid().ToString("N"));
    private static readonly string Secret = Guid.NewGuid().ToString("N");
    private static int _port = 28120;

    public CommandAckTests() => Directory.CreateDirectory(_dir);

    public void Dispose()
    {
        try
        {
            Directory.Delete(_dir, recursive: true);
        }
        catch
        {
            // the listener may still be releasing the directory
        }
    }

    [Fact]
    public void ConfirmedIdIsKeptAndTheOldestFallsOff()
    {
        var path = Path.Combine(_dir, "command-acks.json");
        var store = new CommandAckStore(path);
        Assert.True(store.TryRemember("first", out _));
        for (var n = 0; n < CommandAckStore.MaxRemembered; n++)
            Assert.True(store.TryRemember("id-" + n, out _));
        Assert.False(store.Contains("first"));
        Assert.Equal(CommandAckStore.MaxRemembered, store.Count);

        var again = new CommandAckStore(path);
        Assert.Equal(CommandAckStore.LoadResult.Applied, again.Loaded);
        Assert.False(again.Contains("first"));
        Assert.True(again.Contains("id-0"));
        Assert.False(again.TryRemember("id-0", out _));
    }

    [Fact]
    public void CorruptFileStartsEmpty()
    {
        var path = Path.Combine(_dir, "command-acks.json");
        File.WriteAllText(path, "{not json");
        var store = new CommandAckStore(path);
        Assert.Equal(CommandAckStore.LoadResult.Corrupt, store.Loaded);
        Assert.Equal(0, store.Count);
        Assert.True(store.TryRemember("after", out _));
        Assert.True(store.Contains("after"));
    }

    [Fact]
    public async Task PauseIsNotQueuedTwiceAcrossARestart()
    {
        var path = Path.Combine(_dir, "command-acks.json");
        var calls = new List<string>();
        var port = Interlocked.Increment(ref _port);
        await using (var first = Listen(path, port, calls))
        {
            var ok = await Post(port, "c-pause", "PauseMatch");
            Assert.Equal("confirmed", ok.GetProperty("status").GetString());
            var replay = await Post(port, "c-pause", "PauseMatch");
            Assert.Equal("duplicate", replay.GetProperty("status").GetString());
            Assert.Equal(new[] { "mp_pause_match" }, calls);
        }

        var callsAfter = new List<string>();
        var portAfter = Interlocked.Increment(ref _port);
        await using var second = Listen(path, portAfter, callsAfter);
        var again = await Post(portAfter, "c-pause", "PauseMatch");
        Assert.Equal("duplicate", again.GetProperty("status").GetString());
        Assert.Empty(callsAfter);
        var text = File.ReadAllText(path);
        Assert.Contains("c-pause", text);
        Assert.DoesNotContain("mp_pause_match", text);
    }

    [Fact]
    public async Task LoadIsRememberedAndTheFileHasNoConsoleLine()
    {
        var path = Path.Combine(_dir, "command-acks.json");
        var calls = new List<string>();
        var port = Interlocked.Increment(ref _port);
        await using (var first = Listen(path, port, calls))
        {
            var ok = await Post(port, "c-load", "LoadMatch", """{"map":"de_mirage"}""");
            Assert.Equal("confirmed", ok.GetProperty("status").GetString());
            Assert.Equal(new[] { "changelevel de_mirage" }, calls);
        }

        var text = File.ReadAllText(path);
        Assert.Contains("c-load", text);
        Assert.DoesNotContain("changelevel", text);
        Assert.DoesNotContain("de_mirage", text);

        var callsAfter = new List<string>();
        var portAfter = Interlocked.Increment(ref _port);
        await using var second = Listen(path, portAfter, callsAfter);
        var again = await Post(portAfter, "c-load", "LoadMatch", """{"map":"de_mirage"}""");
        Assert.Equal("duplicate", again.GetProperty("status").GetString());
        Assert.Empty(callsAfter);
    }

    [Fact]
    public async Task HeldLoadPausesOnlyAfterTheMapStarts()
    {
        var calls = new List<string>();
        var port = Interlocked.Increment(ref _port);
        await using var listener = Listen(Path.Combine(_dir, "hold-acks.json"), port, calls);
        var ok = await Post(port, "c-hold", "LoadMatch", """{"map":"de_mirage","hold":true}""");
        Assert.Equal("confirmed", ok.GetProperty("status").GetString());
        Assert.Equal(new[] { "changelevel de_mirage" }, calls);
        Assert.True(listener.ConsumeMapHold());
        Assert.False(listener.ConsumeMapHold());

        var word = await Post(port, "c-word", "LoadMatch", """{"map":"de_mirage","hold":"true"}""");
        Assert.Equal("confirmed", word.GetProperty("status").GetString());
        Assert.False(listener.ConsumeMapHold());

        var again = await Post(port, "c-hold", "LoadMatch", """{"map":"de_mirage","hold":true}""");
        Assert.Equal("duplicate", again.GetProperty("status").GetString());
        Assert.False(listener.ConsumeMapHold());
        Assert.Equal(new[] { "changelevel de_mirage", "changelevel de_mirage" }, calls);

        var badCalls = new List<string>();
        var badPort = Interlocked.Increment(ref _port);
        await using var bad = Listen(Path.Combine(_dir, "hold-bad.json"), badPort, badCalls);
        var refused = await Post(badPort, "c-hold-bad", "LoadMatch", """{"map":"de_mirage","workshop_id":"3070; quit","hold":true}""");
        Assert.Equal("failed", refused.GetProperty("status").GetString());
        Assert.Empty(badCalls);
        Assert.False(bad.ConsumeMapHold());
    }

    [Fact]
    public async Task WorkshopLoadIsOneNumberedCommand()
    {
        var calls = new List<string>();
        var port = Interlocked.Increment(ref _port);
        await using var listener = Listen(Path.Combine(_dir, "command-acks.json"), port, calls);
        var ok = await Post(port, "c-shop", "LoadMatch", """{"map":"aim_redline","workshop_id":"3070293282"}""");
        Assert.Equal("confirmed", ok.GetProperty("status").GetString());
        Assert.Equal(new[] { "host_workshop_map 3070293282" }, calls);

        var badCalls = new List<string>();
        var badPort = Interlocked.Increment(ref _port);
        await using var badListener = Listen(Path.Combine(_dir, "bad-acks.json"), badPort, badCalls);
        var bad = await Post(badPort, "c-shop-bad", "LoadMatch", """{"map":"aim_redline","workshop_id":"3070; quit"}""");
        Assert.Equal("failed", bad.GetProperty("status").GetString());
        Assert.Empty(badCalls);
        Assert.False(File.Exists(Path.Combine(_dir, "bad-acks.json")));
    }

    [Fact]
    public async Task FailedQueueAndBadMapDoNotStick()
    {
        var path = Path.Combine(_dir, "command-acks.json");
        var port = Interlocked.Increment(ref _port);
        await using var listener = Listen(path, port, _ => false);
        var failed = await Post(port, "c-fail", "PauseMatch");
        Assert.Equal("failed", failed.GetProperty("status").GetString());
        var bad = await Post(port, "c-bad", "LoadMatch", """{"map":"de_mirage; quit"}""");
        Assert.Equal("failed", bad.GetProperty("status").GetString());
        Assert.False(File.Exists(path));
    }

    [Fact]
    public async Task AllowlistConfirmIsNotRememberedOnDisk()
    {
        var path = Path.Combine(_dir, "command-acks.json");
        var port = Interlocked.Increment(ref _port);
        await using var listener = Listen(path, port, _ => true);
        var body = await Post(
            port,
            "c-allow",
            "SetPlayerAllowlist",
            """{"steam_ids":["76561198000000001"]}""");
        Assert.Equal("confirmed", body.GetProperty("status").GetString());
        Assert.False(File.Exists(path));
        var again = await Post(
            port,
            "c-allow",
            "SetPlayerAllowlist",
            """{"steam_ids":["76561198000000001"]}""");
        Assert.Equal("duplicate", again.GetProperty("status").GetString());
    }

    [Fact]
    public async Task SpectatorMoveIsRememberedOnlyWhenItWorked()
    {
        var path = Path.Combine(_dir, "spec-acks.json");
        var port = Interlocked.Increment(ref _port);
        var moved = 0;
        await using var listener = Listen(path, port, new List<string>());
        listener.MoveSpectators = ids =>
        {
            moved += ids.Count;
            return moved == 1;
        };

        var failed = await Post(port, "c-spec", "MoveToSpectator", """{"steam_ids":[]}""");
        Assert.Equal("failed", failed.GetProperty("status").GetString());
        Assert.False(File.Exists(path) && File.ReadAllText(path).Contains("c-spec"));

        var ok = await Post(port, "c-spec", "MoveToSpectator", """{"steam_ids":["76561198000000001"]}""");
        Assert.Equal("confirmed", ok.GetProperty("status").GetString());
        Assert.DoesNotContain("76561198000000001", File.ReadAllText(path));
        Assert.Contains("c-spec", File.ReadAllText(path));

        var again = await Post(port, "c-spec", "MoveToSpectator", """{"steam_ids":["76561198000000001"]}""");
        Assert.Equal("duplicate", again.GetProperty("status").GetString());
        Assert.Equal(1, moved);
    }

    [Fact]
    public async Task DemoUsesUniqueFilenameAndStopsOnce()
    {
        var port = Interlocked.Increment(ref _port);
        var calls = new List<string>();
        await using var listener = Listen(Path.Combine(_dir, "acks.json"), port, calls);
        await Post(port, "bad id", "StartDemo");
        await Post(port, "0123456789abcdef", "StartDemo");
        await Post(port, "0123456789abcdef", "StartDemo");
        await Post(port, "stop", "StopDemo");
        await Post(port, "stop", "StopDemo");
        Assert.Equal(new[] { "tv_record studio_0123456789abcdef", "tv_stoprecord" }, calls);
    }

    [Fact]
    public async Task PreviousMatchCannotPauseTheCurrentGame()
    {
        var port = Interlocked.Increment(ref _port);
        var calls = new List<string>();
        await using var listener = Listen(Path.Combine(_dir, "acks.json"), port, calls);
        using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
        using var response = await Signed(client, $"http://127.0.0.1:{port}/v1/commands",
            new { type = "PauseMatch", command_id = "old", match_id = "old" });
        Assert.Equal(System.Net.HttpStatusCode.Conflict, response.StatusCode);
        Assert.Empty(calls);
    }

    private CommandListener Listen(string path, int port, List<string> calls) =>
        Listen(path, port, command =>
        {
            calls.Add(command);
            return true;
        });

    private CommandListener Listen(string path, int port, Func<string, bool> queue)
    {
        var config = new StkBridgeConfig
        {
            MatchId = "m_test",
            ServerId = "srv_test",
            CommandListenHost = "127.0.0.1",
            CommandListenPort = port,
            WebhookSecret = Secret,
        };
        var listener = new CommandListener(
            config,
            new SequenceCounter(),
            new MatchLiveState(),
            acks: new CommandAckStore(path))
        {
            RunConsole = queue,
        };
        listener.Start();
        return listener;
    }

    private static Task<HttpResponseMessage> Signed(HttpClient client, string url, object body)
    {
        var bytes = JsonSerializer.SerializeToUtf8Bytes(body);
        var content = new ByteArrayContent(bytes);
        content.Headers.Add("X-STK-Signature", WebhookClient.SignBody(Secret, bytes));
        return client.PostAsync(url, content);
    }

    [Fact]
    public async Task InvalidRosterCannotTriggerAKick()
    {
        var port = Interlocked.Increment(ref _port);
        await using var listener = Listen(Path.Combine(_dir, "acks.json"), port, _ => true);
        var changes = 0;
        listener.AfterAllowlistApplied = () => changes++;
        var response = await Post(port, "bad-roster", "SetPlayerAllowlist",
            """{"steam_ids":["76561198000000001","invalid"]}""");
        Assert.Equal("failed", response.GetProperty("status").GetString());
        Assert.Equal(0, changes);
    }

    [Fact]
    public async Task SimultaneousCommandsExecuteOnce()
    {
        var port = Interlocked.Increment(ref _port);
        var calls = new List<string>();
        await using var listener = Listen(Path.Combine(_dir, "acks.json"), port, calls);
        var replies = await Task.WhenAll(Enumerable.Range(0, 5).Select(_ => Post(port, "one", "PauseMatch")));
        Assert.Single(calls);
        Assert.Single(replies, reply => reply.GetProperty("status").GetString() == "confirmed");
    }

    [Fact]
    public async Task OnlyCurrentSignedCommandsReachConsole()
    {
        var port = Interlocked.Increment(ref _port);
        var calls = new List<string>();
        await using var listener = Listen(Path.Combine(_dir, "acks.json"), port, calls);
        using var client = new HttpClient();
        var url = $"http://127.0.0.1:{port}/v1/commands";
        var cmd = new { type = "PauseMatch", command_id = "check", match_id = "m_test",
            server_id = "srv_test", timestamp = DateTimeOffset.UtcNow };
        Assert.Equal(401, (int)(await client.PostAsync(url, new StringContent("{}"))).StatusCode);
        Assert.Equal(413, (int)(await client.PostAsync(url, new ByteArrayContent(new byte[34000]))).StatusCode);
        Assert.Equal(409, (int)(await Signed(client, url, cmd with { timestamp = cmd.timestamp.AddMinutes(-3) })).StatusCode);
        Assert.Equal(409, (int)(await Signed(client, url, cmd with { server_id = "other" })).StatusCode);
        Assert.Empty(calls);
    }

    private static async Task<JsonElement> Post(int port, string commandId, string type, string payload = "{}")
    {
        using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
        var body = new
        {
            command_id = commandId,
            type,
            match_id = "m_test",
            server_id = "srv_test",
            timestamp = DateTimeOffset.UtcNow,
            payload = JsonDocument.Parse(payload).RootElement,
        };
        var response = await Signed(client, $"http://127.0.0.1:{port}/v1/commands", body);
        response.EnsureSuccessStatusCode();
        using var doc = JsonDocument.Parse(await response.Content.ReadAsStringAsync());
        return doc.RootElement.Clone();
    }
}
