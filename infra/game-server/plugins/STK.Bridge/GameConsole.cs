using System.Text.RegularExpressions;

namespace STK.Bridge;

/// <summary>
/// Builds one console line. The map token is checked so a second command cannot be smuggled in.
/// </summary>
public static class GameConsole
{
    private static readonly Regex MapToken = new("^[a-z0-9_]{2,32}$", RegexOptions.CultureInvariant);
    private static readonly Regex WorkshopId = new("^[0-9]{1,20}$", RegexOptions.CultureInvariant);

    public static bool TryBuild(string type, string? map, out string command, out string? error)
        => TryBuild(type, map, null, out command, out error);

    public static bool TryBuild(string type, string? map, string? workshopId, out string command, out string? error)
    {
        command = "";
        error = null;
        switch (type)
        {
            case "StartDemo":
                if (map is null || !Regex.IsMatch(map, @"\A[a-f0-9]{16}\z", RegexOptions.CultureInvariant))
                {
                    error = "demo_id";
                    return false;
                }
                command = "tv_record studio_" + map;
                return true;
            case "StopDemo":
                command = "tv_stoprecord";
                return true;
            case "PauseMatch":
            case "ForfeitMatch":
                command = "mp_pause_match";
                return true;
            case "ResumeMatch":
                command = "mp_unpause_match";
                return true;
            case "LoadMatch":
                var workshop = (workshopId ?? "").Trim();
                if (workshop.Length > 0)
                {
                    if (!WorkshopId.IsMatch(workshop))
                    {
                        error = "workshop";
                        return false;
                    }
                    command = "host_workshop_map " + workshop;
                    return true;
                }
                var token = (map ?? "").Trim().ToLowerInvariant();
                if (!MapToken.IsMatch(token))
                {
                    error = "map_name";
                    return false;
                }
                command = "changelevel " + token;
                return true;
            default:
                error = "unknown_type";
                return false;
        }
    }
}
