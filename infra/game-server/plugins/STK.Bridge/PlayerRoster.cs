namespace STK.Bridge;

/// <summary>
/// CONTRACT snapshot.players shaping (CSS-free; unit-tested).
/// team_a = CT (teamNum 3), team_b = T (teamNum 2).
/// </summary>
public static class PlayerRoster
{
    public sealed record Pawn(
        string? SteamId,
        string Name,
        int TeamNum,
        int Hp,
        int Armor,
        bool Helmet,
        int Money,
        string? WeaponDesigner,
        IReadOnlyList<string> InventoryDesigners,
        bool Alive,
        bool IsBot = false,
        bool Details = true, int? Slot = null);

    public static string? SideFromTeamNum(int teamNum) =>
        teamNum == 3 ? "team_a" : teamNum == 2 ? "team_b" : null;

    public static string NormalizeWeapon(string? designer)
    {
        if (string.IsNullOrWhiteSpace(designer))
            return "";
        var name = designer.Trim();
        const string prefix = "weapon_";
        if (name.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
            name = name[prefix.Length..];
        return name.ToLowerInvariant();
    }

    public static string? NadeKey(string? designer)
    {
        var w = NormalizeWeapon(designer);
        return w switch
        {
            "hegrenade" => "he",
            "flashbang" => "flash",
            "smokegrenade" => "smoke",
            "molotov" => "molotov",
            "incgrenade" => "incgrenade",
            "decoy" => "decoy",
            _ => null,
        };
    }

    /// <summary>
    /// Rifle/AWP in inventory beats the knife still in hands after a buy.
    /// </summary>
    public static string DisplayWeapon(string? activeDesigner, IEnumerable<string>? inventory)
    {
        var inv = new HashSet<string>(StringComparer.Ordinal);
        if (inventory is not null)
        {
            foreach (var d in inventory)
            {
                var w = NormalizeWeapon(d);
                if (w.Length > 0)
                    inv.Add(w);
            }
        }

        foreach (var ranked in WeaponPriority)
        {
            if (inv.Contains(ranked))
                return ranked;
        }

        foreach (var w in inv)
        {
            if (IsGun(w))
                return w;
        }

        return NormalizeWeapon(activeDesigner);
    }

    public static bool IsGun(string weapon)
    {
        if (string.IsNullOrWhiteSpace(weapon))
            return false;
        if (NadeKey(weapon) is not null)
            return false;
        if (weapon is "c4" or "taser" or "healthshot")
            return false;
        if (weapon.StartsWith("knife", StringComparison.Ordinal))
            return false;
        return true;
    }

    private static readonly string[] WeaponPriority =
    [
        "awp", "ssg08", "scar20", "g3sg1",
        "ak47", "m4a1_silencer", "m4a1", "aug", "sg556", "famas", "galilar",
        "mp9", "mac10", "mp7", "mp5sd", "ump45", "p90", "bizon",
        "nova", "xm1014", "mag7", "sawedoff", "m249", "negev",
        "deagle", "revolver", "usp_silencer", "glock", "p250", "elite",
        "fiveseven", "tec9", "cz75a", "hkp2000",
    ];

    public static IReadOnlyList<string> NadesFromInventory(IEnumerable<string>? designers)
    {
        if (designers is null)
            return [];
        var nades = new List<string>();
        foreach (var d in designers)
        {
            var key = NadeKey(d);
            if (key is not null)
                nades.Add(key);
        }
        return nades;
    }

    public static object? ToSnapshotPlayer(Pawn pawn)
    {
        var side = SideFromTeamNum(pawn.TeamNum);
        var name = (pawn.Name ?? "").Trim();
        if (side is null || name.Length == 0)
            return null;
        var steam = string.IsNullOrWhiteSpace(pawn.SteamId) ? null : pawn.SteamId.Trim();
        return new
        {
            steam_id = pawn.IsBot ? null : steam,
            is_bot = pawn.IsBot,
            slot = pawn.Slot,
            details = pawn.Details,
            name,
            side,
            hp = Math.Max(0, pawn.Hp),
            armor = Math.Max(0, pawn.Armor),
            helmet = pawn.Helmet,
            money = Math.Max(0, pawn.Money),
            weapon = DisplayWeapon(pawn.WeaponDesigner, pawn.InventoryDesigners),
            nades = NadesFromInventory(pawn.InventoryDesigners),
            alive = pawn.Alive,
        };
    }

    public static object[] ToSnapshotPlayers(IEnumerable<Pawn> pawns)
    {
        var list = new List<object>();
        foreach (var pawn in pawns)
        {
            var row = ToSnapshotPlayer(pawn);
            if (row is not null)
                list.Add(row);
        }
        return [.. list];
    }
}
