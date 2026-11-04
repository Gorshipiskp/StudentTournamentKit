using System.Text.Json;

namespace STK.Bridge;

/// <summary>
/// Confirmed command ids on disk so a restart does not run the same command twice.
/// Failed commands are not stored: a real retry must still be allowed.
/// </summary>
public sealed class CommandAckStore
{
    public const int MaxRemembered = 256;

    private readonly string? _path;
    private readonly object _gate = new();
    private readonly Queue<string> _order = new();
    private readonly HashSet<string> _known = new(StringComparer.Ordinal);

    public CommandAckStore(string? path = null)
    {
        _path = string.IsNullOrWhiteSpace(path) ? null : path;
        Load();
    }

    public enum LoadResult { Missing, Applied, Corrupt }

    public LoadResult Loaded { get; private set; } = LoadResult.Missing;

    public bool Contains(string id)
    {
        lock (_gate)
            return _known.Contains(id);
    }

    public int Count
    {
        get
        {
            lock (_gate)
                return _order.Count;
        }
    }

    /// <summary>
    /// Remember a confirmed id. False when it was already known.
    /// The evicted id fell off the 256-long tail.
    /// </summary>
    public bool TryRemember(string id, out string? evicted)
    {
        evicted = null;
        if (string.IsNullOrEmpty(id))
            return false;
        lock (_gate)
        {
            if (!_known.Add(id))
                return false;
            _order.Enqueue(id);
            while (_order.Count > MaxRemembered)
            {
                evicted = _order.Dequeue();
                _known.Remove(evicted);
            }
            TrySave();
            return true;
        }
    }

    private void Load()
    {
        if (_path is null || !File.Exists(_path))
        {
            Loaded = LoadResult.Missing;
            return;
        }

        try
        {
            var json = File.ReadAllText(_path);
            if (string.IsNullOrWhiteSpace(json))
            {
                Loaded = LoadResult.Corrupt;
                return;
            }

            using var doc = JsonDocument.Parse(json);
            if (!doc.RootElement.TryGetProperty("ids", out var arr) || arr.ValueKind != JsonValueKind.Array)
            {
                Loaded = LoadResult.Corrupt;
                return;
            }

            foreach (var item in arr.EnumerateArray())
            {
                if (item.ValueKind != JsonValueKind.String)
                {
                    Loaded = LoadResult.Corrupt;
                    _order.Clear();
                    _known.Clear();
                    return;
                }

                var id = item.GetString();
                if (string.IsNullOrEmpty(id) || !_known.Add(id))
                    continue;
                _order.Enqueue(id);
            }

            while (_order.Count > MaxRemembered)
            {
                var old = _order.Dequeue();
                _known.Remove(old);
            }

            Loaded = LoadResult.Applied;
        }
        catch
        {
            _order.Clear();
            _known.Clear();
            Loaded = LoadResult.Corrupt;
        }
    }

    private void TrySave()
    {
        if (_path is null)
            return;
        try
        {
            var dir = Path.GetDirectoryName(_path);
            if (!string.IsNullOrEmpty(dir))
                Directory.CreateDirectory(dir);
            var json = JsonSerializer.Serialize(new { ids = _order.ToArray() });
            var tmp = _path + ".tmp";
            File.WriteAllText(tmp, json);
            File.Move(tmp, _path, overwrite: true);
        }
        catch
        {
            // The id stays in memory. A restart may run the command once more.
        }
    }
}
