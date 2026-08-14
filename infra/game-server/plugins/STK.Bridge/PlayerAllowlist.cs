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
    public IReadOnlyList<string> Replace(IEnumerable<string?> steamIds)
    {
        var seen = new HashSet<string>(StringComparer.Ordinal);
        var ordered = new List<string>();
        foreach (var raw in steamIds)
        {
            if (string.IsNullOrWhiteSpace(raw))
                continue;
            var sid = raw.Trim();
            if (!seen.Add(sid))
                continue;
            ordered.Add(sid);
        }

        lock (_gate)
        {
            _ids = new HashSet<string>(ordered, StringComparer.Ordinal);
            _applied = true;
        }

        return ordered;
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
}
