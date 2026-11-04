using System.Text.Json;

namespace STK.Bridge;

/// <summary>
/// Who may stay on the DS after SetPlayerAllowlist (CONTRACT).
/// One kicker: Bridge. LoadMatch must not clear this set.
/// </summary>
public sealed class PlayerAllowlist
{
    public const string KickMessage = "нет в составе матча";

    private readonly object _gate = new();
    private HashSet<string> _ids = new(StringComparer.Ordinal);
    private bool _applied;
    private string? _storePath;

    public void BindStore(string path) => _storePath = path;

    public enum LoadResult { Missing, Applied, Corrupt }

    public LoadResult LoadStore()
    {
        if (string.IsNullOrWhiteSpace(_storePath) || !File.Exists(_storePath))
            return LoadResult.Missing;
        try
        {
            var json = File.ReadAllText(_storePath);
            using var doc = JsonDocument.Parse(json);
            if (!doc.RootElement.TryGetProperty("steam_ids", out var arr) || arr.ValueKind != JsonValueKind.Array)
                return CloseCorrupt();
            var ids = new List<string?>();
            foreach (var item in arr.EnumerateArray())
            {
                if (item.ValueKind != JsonValueKind.String)
                    return CloseCorrupt();
                ids.Add(item.GetString());
            }
            Replace(ids, persist: false);
            return LoadResult.Applied;
        }
        catch (JsonException)
        {
            return CloseCorrupt();
        }
        catch (IOException)
        {
            return CloseCorrupt();
        }
    }

    private LoadResult CloseCorrupt()
    {
        lock (_gate)
        {
            _ids = new HashSet<string>(StringComparer.Ordinal);
            _applied = true;
        }
        return LoadResult.Corrupt;
    }

    public bool Applied
    {
        get
        {
            lock (_gate)
                return _applied;
        }
    }

    public string[] SteamIds
    {
        get
        {
            lock (_gate)
                return _ids.ToArray();
        }
    }

    /// <summary>
    /// Replace the set. Empty list is valid: on a live match nobody is let in (F3).
    /// </summary>
    public IReadOnlyList<string> Replace(IEnumerable<string?> steamIds) =>
        Replace(steamIds, persist: true);

    private IReadOnlyList<string> Replace(IEnumerable<string?> steamIds, bool persist)
    {
        var seen = new HashSet<string>(StringComparer.Ordinal);
        var ordered = new List<string>();
        foreach (var raw in steamIds)
        {
            if (string.IsNullOrWhiteSpace(raw))
                continue;
            var sid = raw.Trim();
            if (!IsSteamId64(sid) || !seen.Add(sid))
                continue;
            ordered.Add(sid);
        }

        lock (_gate)
        {
            _ids = new HashSet<string>(ordered, StringComparer.Ordinal);
            _applied = true;
        }

        var stored = ordered;
        if (persist)
            SaveStore(stored);
        return stored;
    }

    private void SaveStore(IReadOnlyList<string> ids)
    {
        if (string.IsNullOrWhiteSpace(_storePath))
            return;
        var json = JsonSerializer.Serialize(new { steam_ids = ids });
        var tmp = _storePath + ".tmp";
        File.WriteAllText(tmp, json);
        File.Move(tmp, _storePath, overwrite: true);
    }

    /// <summary>Add one SteamID64; the list becomes the connect gate (same as Platform apply).</summary>
    public IReadOnlyList<string> Add(string? steamId) =>
        Replace(SteamIds.Concat([steamId]));

    /// <summary>Remove one SteamID64; remaining set stays the gate.</summary>
    public IReadOnlyList<string> Remove(string? steamId)
    {
        var sid = (steamId ?? "").Trim();
        return Replace(SteamIds.Where(x => !string.Equals(x, sid, StringComparison.Ordinal)));
    }

    /// <summary>Stop kicking until the next apply (local pickup / RCON).</summary>
    public void Open()
    {
        lock (_gate)
            _applied = false;
    }

    /// <summary>Empty the set and stop kicking (RCON convenience; Platform empty list still kicks all).</summary>
    public void ClearAndOpen()
    {
        lock (_gate)
        {
            _ids = new HashSet<string>(StringComparer.Ordinal);
            _applied = false;
        }
    }

    /// <summary>
    /// Connect gate. Bots / GOTV are not kicked. Until the command is applied, do not kick
    /// (local DS before Platform). After apply: not in set → kick, including empty set.
    /// </summary>
    public bool ShouldKickConnecting(bool isBot, bool isHltv, string? steamId64)
    {
        if (isBot || isHltv)
            return false;
        if (steamId64 is "0")
            return false;

        lock (_gate)
        {
            if (!_applied)
                return false;
            if (string.IsNullOrWhiteSpace(steamId64))
                return true;
            return !_ids.Contains(steamId64.Trim());
        }
    }

    internal static bool IsSteamId64(string sid)
    {
        if (sid.Length != 17)
            return false;
        foreach (var ch in sid)
        {
            if (ch is < '0' or > '9')
                return false;
        }
        return true;
    }
}
