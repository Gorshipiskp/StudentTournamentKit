namespace STK.Bridge;

/// <summary>
/// Runtime config — mirrors Fake + CONTRACT (infra/game-server/CONTRACT.md).
/// Loaded from config.json next to the plugin DLL (or CSS config hook later).
/// </summary>
public sealed class StkBridgeConfig
{
    public string PlatformUrl { get; set; } = "http://127.0.0.1:8000";
    public string WebhookSecret { get; set; } = "change_me";
    public string MatchId { get; set; } = "m_dev";
    public string ServerId { get; set; } = "srv_dev";
    public string ProtocolVersion { get; set; } = "1";
    public string BridgeVersion { get; set; } = "0.2.0";
    public int HeartbeatIntervalSeconds { get; set; } = 15;
    public string CommandListenHost { get; set; } = "127.0.0.1";
    public int CommandListenPort { get; set; } = 27099;
    public string EventsPath { get; set; } = "/api/v1/internal/cs2/events";

    public bool ReadPlayerDetails { get; set; }
    public bool ReadBombTimer { get; set; } = true;

    public bool IsConfigured()
    {
        return CommandAuth.HasRealSecret(WebhookSecret)
            && Uri.TryCreate(PlatformUrl, UriKind.Absolute, out var address)
            && address.Scheme is "http" or "https" && address.UserInfo.Length == 0
            && address.Query.Length == 0 && address.Fragment.Length == 0
            && BridgeIdentity.TryNormalizeId(ServerId, out var sid, out _) && ServerId == sid
            && BridgeIdentity.TryNormalizeId(MatchId, out var mid, out _) && MatchId == mid
            && CommandListenPort is > 0 and <= 65535;
    }

    public string EventsUrl =>
        PlatformUrl.TrimEnd('/') + (EventsPath.StartsWith('/') ? EventsPath : "/" + EventsPath);
}
