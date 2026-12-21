using STK.Bridge;
using System.Collections.Concurrent;

// Use the actual HTTP components from the plugin. No game engine or RCON.
var config = new StkBridgeConfig
{
    PlatformUrl = $"http://127.0.0.1:{int.Parse(args[0])}",
    CommandListenPort = int.Parse(args[1]),
    ServerId = "studio-test",
    MatchId = args[2],
    WebhookSecret = Environment.GetEnvironmentVariable("STUDIO_BRIDGE_SECRET")!,
    BridgeVersion = "loop"
};
var ids = new[] { "76561198000000000", "76561198000000001" };
var players = ids.Select((steam_id,i) => new
{
    steam_id, side = i == 0 ? "team_a" : "team_b", hp = 100, money = 800, weapon = "usp_silencer", alive = true,
}).ToArray();
var sequence = new SequenceCounter();
var webhooks = new WebhookClient(config, sequence);
var heartbeat = new HeartbeatService(webhooks, config);
var calls = new ConcurrentQueue<string>();
var state = new MatchLiveState();
await using var commands = new CommandListener(config, sequence, state)
{
    RunConsole = line => { calls.Enqueue(line); return true; }
};
commands.Start();
var paused = false;
var count = 0;
using var timer = new CancellationTokenSource(TimeSpan.FromSeconds(60));
while (!timer.IsCancellationRequested)
{
    while (calls.TryDequeue(out var line))
    {
        paused = line switch
        {
            "mp_pause_match" when count == 0 => true,
            "mp_unpause_match" when count == 1 => false,
            _ => throw new InvalidOperationException("Unexpected game command.")
        };
        count++;
        Console.WriteLine(line);
    }
    await heartbeat.SendOnceAsync(players, timer.Token, "de_mirage", "freeze", paused, state.Allowlist.SteamIds);
    if (count == 2 && !paused)
    {
        await webhooks.EmitAsync("round_end", new { phase = "freeze", map="de_mirage", players, score = new { team_a = 1, team_b = 0 } });
        break;
    }
    await Task.Delay(150);
}
return count == 2 ? 0 : 1;
