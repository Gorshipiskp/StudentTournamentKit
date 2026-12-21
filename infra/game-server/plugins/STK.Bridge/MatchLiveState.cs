namespace STK.Bridge;

/// <summary>
/// In-memory match view for webhooks + snapshot (CONTRACT §3 / §5).
/// Mapping: team_a = CT, team_b = T (documented; MatchZy team1/team2 not used in domain).
/// Round is observed from the game (not a forever-incrementing counter).
/// </summary>
public sealed class MatchLiveState
{
    private readonly object _gate = new();

    public int Round { get; private set; }
    public int ScoreTeamA { get; private set; }
    public int ScoreTeamB { get; private set; }
    public string Phase { get; private set; } = "warmup";
    public string? Map { get; private set; }
    public bool Loaded { get; private set; }
    public bool Paused { get; private set; }
    public bool Completed { get; private set; }
    public string? WinnerSide { get; private set; }
    public PlayerAllowlist Allowlist { get; } = new();
    private object[] _players = [];
    private object? _mvp;
    private readonly RoundKillTracker _roundKills = new();
    private DateTimeOffset? _plantedAtUtc;
    private int _plantTimerSec = 40;
    private int? _plantSite;

    public void ObservePause(bool? paused)
    {
        if (paused.HasValue)
            lock (_gate) Paused = paused.Value;
    }

    public void Observe(
        int round,
        int scoreA,
        int scoreB,
        string phase,
        string? map,
        string? winnerSide = null)
    {
        lock (_gate)
        {
            Round = Math.Max(0, round);
            ScoreTeamA = scoreA;
            ScoreTeamB = scoreB;
            Phase = string.IsNullOrWhiteSpace(phase) ? Phase : phase;
            if (!string.IsNullOrWhiteSpace(map))
                Map = map;
            if (winnerSide is not null)
                WinnerSide = winnerSide;
            Loaded = true;
        }
    }

    public void ObserveMvp(string? steamId, string name, string reason)
    {
        lock (_gate)
        {
            var nick = (name ?? "").Trim();
            if (nick.Length == 0)
                return;
            var steam = string.IsNullOrWhiteSpace(steamId) || steamId == "0" ? null : steamId.Trim();
            _mvp = new { steam_id = steam, name = nick, reason };
        }
    }

    public void ClearMvp()
    {
        lock (_gate)
        {
            _mvp = null;
        }
    }

    public void ObservePlayers(IReadOnlyList<object>? players)
    {
        lock (_gate)
        {
            _players = players is null ? [] : [.. players];
        }
    }

    public void ClearRoundKills()
    {
        lock (_gate)
        {
            _roundKills.Reset();
        }
    }

    public void ObservePlant(int site, int timerSec = 40)
    {
        lock (_gate)
        {
            _plantedAtUtc = DateTimeOffset.UtcNow;
            _plantTimerSec = Math.Max(1, timerSec);
            _plantSite = site;
        }
    }

    public void ClearPlant()
    {
        lock (_gate)
        {
            _plantedAtUtc = null;
            _plantSite = null;
        }
    }

    public object BombPlantedPayload(int site, int timerSec = 40)
    {
        ObservePlant(site, timerSec);
        return new { site, timer_sec = timerSec };
    }

    public object BombDefuseStartPayload(bool hasKit)
    {
        lock (_gate)
        {
            return new
            {
                has_kit = hasKit,
                timer_sec = hasKit ? 5 : 10,
                site = _plantSite,
                plant_timer_sec = RemainingPlantSecLocked(),
            };
        }
    }

    public object BombDefuseAbortPayload()
    {
        lock (_gate)
        {
            return new
            {
                site = _plantSite,
                timer_sec = RemainingPlantSecLocked(),
            };
        }
    }

    private int RemainingPlantSecLocked()
    {
        if (_plantedAtUtc is null)
            return _plantTimerSec;
        var left = _plantTimerSec - (DateTimeOffset.UtcNow - _plantedAtUtc.Value).TotalSeconds;
        return Math.Max(0, (int)Math.Ceiling(left));
    }

    public int NoteRoundKill(string? attackerKey)
    {
        lock (_gate)
        {
            return _roundKills.Note(attackerKey);
        }
    }

    public object PlayerDeathPayload(
        string? victimSteam,
        string victimName,
        string? victimSide,
        string? attackerSteam,
        string attackerName,
        string? attackerSide,
        string weapon,
        bool headshot,
        int killsInRound)
    {
        lock (_gate)
        {
            return new
            {
                victim = new { steam_id = victimSteam, name = victimName, side = victimSide },
                attacker = string.IsNullOrWhiteSpace(attackerName)
                    ? null
                    : new { steam_id = attackerSteam, name = attackerName, side = attackerSide },
                weapon,
                headshot,
                kills_in_round = killsInRound,
                ace = killsInRound >= 5,
                players = _players,
            };
        }
    }

    public object Snapshot(string matchId, string serverId, int lastSequence)
    {
        lock (_gate)
        {
            return new
            {
                match_id = matchId,
                server_id = serverId,
                map = Map,
                round = Round,
                score = new { team_a = ScoreTeamA, team_b = ScoreTeamB },
                phase = Phase,
                paused = Paused,
                loaded = Loaded,
                completed = Completed,
                last_sequence = lastSequence,
                players = _players,
                allowlist = new { steam_ids = Allowlist.SteamIds },
            };
        }
    }

    public object RoundStartPayload()
    {
        lock (_gate)
        {
            return new { round = Round, phase = Phase, players = _players };
        }
    }

    public object RoundEndPayload()
    {
        lock (_gate)
        {
            return new
            {
                round = Round,
                score = new { team_a = ScoreTeamA, team_b = ScoreTeamB },
                map = Map,
                phase = Phase,
                winner = WinnerSide,
                players = _players,
                mvp = _mvp,
            };
        }
    }

    public static object BombSitePayload(int site) =>
        new { site };
}
