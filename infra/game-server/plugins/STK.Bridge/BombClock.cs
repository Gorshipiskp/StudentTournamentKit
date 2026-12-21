using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace STK.Bridge;

/// <summary>Periodic read on the game thread. Unknown is distinct from an inactive timer.</summary>
public sealed record BombClock(bool active, string? site = null, double seconds = 0, double duration = 0)
{
    public static BombClock Measure(bool ticking, int index, float blow, float now, float length)
    {
        var left = blow - now;
        if (!ticking || !float.IsFinite(left) || left <= 0 || left > 120)
            return new(false);
        var total = float.IsFinite(length) && length > 0 && length <= 120 ? length : left;
        return new(true, index switch { 0 => "A", 1 => "B", _ => null }, left, Math.Max(total, left));
    }

    public static BombClock? Read()
    {
        try
        {
            foreach (var bomb in Utilities.FindAllEntitiesByDesignerName<CPlantedC4>("planted_c4"))
            {
                if (!bomb.IsValid || !bomb.BombTicking) continue;
                return Measure(true, bomb.BombSite, bomb.C4Blow, Server.CurrentTime, bomb.TimerLength);
            }
            return new(false);
        }
        catch (Exception)
        {
            // Entity unavailable during round or map transition.
            return null;
        }
    }
}
