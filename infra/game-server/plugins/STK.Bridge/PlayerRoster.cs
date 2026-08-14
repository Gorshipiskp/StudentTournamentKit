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
        bool Alive);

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
            steam_id = steam,
            name,
            side,
            hp = Math.Max(0, pawn.Hp),
            armor = Math.Max(0, pawn.Armor),
            helmet = pawn.Helmet,
            money = Math.Max(0, pawn.Money),
            weapon = NormalizeWeapon(pawn.WeaponDesigner),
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
