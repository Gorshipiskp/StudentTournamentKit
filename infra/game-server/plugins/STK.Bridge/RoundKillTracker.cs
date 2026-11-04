namespace STK.Bridge;

/// <summary>
/// Per-round kill counts (CSS-free). Ace = 5.
/// </summary>
public sealed class RoundKillTracker
{
    private readonly object _gate = new();
    private readonly Dictionary<string, int> _byAttacker = new(StringComparer.Ordinal);

    public void Reset()
    {
        lock (_gate)
            _byAttacker.Clear();
    }

    public int Note(string? attackerKey)
    {
        var key = (attackerKey ?? "").Trim();
        if (key.Length == 0)
            return 0;
        lock (_gate)
        {
            _byAttacker.TryGetValue(key, out var n);
            n += 1;
            _byAttacker[key] = n;
            return n;
        }
    }
}
