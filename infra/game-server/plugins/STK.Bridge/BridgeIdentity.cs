using System.Text.Json;
using System.Text.Json.Nodes;

namespace STK.Bridge;

/// <summary>
/// Match/server id rules + persist into config.json (no secrets in logs).
/// </summary>
public static class BridgeIdentity
{
    public const int MaxIdLength = 64;

    public static bool TryNormalizeId(string? raw, out string id, out string error)
    {
        id = (raw ?? "").Trim();
        if (id.Length == 0)
        {
            error = "пустой id";
            return false;
        }

        if (id.Length > MaxIdLength)
        {
            error = $"длиннее {MaxIdLength} символов";
            return false;
        }

        foreach (var c in id)
        {
            if (char.IsAsciiLetterOrDigit(c) || c is '_' or '-')
                continue;
            error = "только латиница, цифры, _ и -";
            return false;
        }

        error = "";
        return true;
    }

    public static void UpsertStringFields(string path, IReadOnlyDictionary<string, string> fields)
    {
        JsonObject root;
        if (File.Exists(path))
        {
            var text = File.ReadAllText(path);
            root = JsonNode.Parse(string.IsNullOrWhiteSpace(text) ? "{}" : text) as JsonObject
                   ?? new JsonObject();
        }
        else
        {
            root = new JsonObject();
        }

        foreach (var (key, value) in fields)
            root[key] = value;

        var json = root.ToJsonString(new JsonSerializerOptions { WriteIndented = true });
        var temp = path + ".tmp";
        File.WriteAllText(temp, json + Environment.NewLine);
        File.Move(temp, path, overwrite: true);
    }

    public static void CopyPublicFields(StkBridgeConfig from, StkBridgeConfig to)
    {
        to.PlatformUrl = from.PlatformUrl;
        to.WebhookSecret = from.WebhookSecret;
        to.MatchId = from.MatchId;
        to.ServerId = from.ServerId;
        to.ProtocolVersion = from.ProtocolVersion;
        to.BridgeVersion = from.BridgeVersion;
        to.HeartbeatIntervalSeconds = from.HeartbeatIntervalSeconds;
        to.EventsPath = from.EventsPath;
        to.ReadPlayerDetails = from.ReadPlayerDetails;
        to.ReadBombTimer = from.ReadBombTimer;
        // Command listen host/port stay as started — need process restart to rebind.
    }
}
