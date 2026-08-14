using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace STK.Bridge;

/// <summary>
/// Read connected CT/T pawns for GetSnapshot / heartbeat (CONTRACT players[]).
/// Fail-open: never throw out of GetSnapshot.
/// </summary>
public static class GamePlayerReader
{
    public static object[] Read()
    {
        var pawns = new List<PlayerRoster.Pawn>();
        try
        {
            foreach (var player in Utilities.GetPlayers())
            {
                var pawn = TryReadPawn(player);
                if (pawn is not null)
                    pawns.Add(pawn);
            }
        }
        catch
        {
            // entity list not ready
        }

        return PlayerRoster.ToSnapshotPlayers(pawns);
    }

    private static PlayerRoster.Pawn? TryReadPawn(CCSPlayerController? player)
    {
        try
        {
            if (player is null || !player.IsValid)
                return null;
            if (player.IsHLTV)
                return null;

            var teamNum = player.TeamNum;
            if (PlayerRoster.SideFromTeamNum(teamNum) is null)
                return null;

            var name = player.PlayerName ?? "";
            if (string.IsNullOrWhiteSpace(name))
                return null;

            var steam = player.AuthorizedSteamID?.SteamId64.ToString();
            if (steam == "0")
                steam = null;

            var hp = 0;
            var armor = 0;
            var helmet = false;
            var alive = player.PawnIsAlive;
            string? weapon = null;
            var inventory = new List<string>();

            var pawn = player.PlayerPawn?.Value;
            if (pawn is not null && pawn.IsValid)
            {
                hp = pawn.Health;
                armor = pawn.ArmorValue;
                alive = hp > 0 && pawn.LifeState == 0;
                helmet = ReadHelmet(pawn);
                weapon = ReadActiveWeapon(pawn);
                inventory = ReadInventory(pawn);
            }

            var money = 0;
            try
            {
                if (player.InGameMoneyServices is not null)
                    money = player.InGameMoneyServices.Account;
            }
            catch
            {
                // schema mismatch
            }

            return new PlayerRoster.Pawn(
                steam,
                name,
                teamNum,
                hp,
                armor,
                helmet,
                money,
                weapon,
                inventory,
                alive);
        }
        catch
        {
            return null;
        }
    }

    private static bool ReadHelmet(CCSPlayerPawn pawn)
    {
        try
        {
            if (pawn.ItemServices is null)
                return false;
            var items = new CCSPlayer_ItemServices(pawn.ItemServices.Handle);
            return items.HasHelmet;
        }
        catch
        {
            return false;
        }
    }

    private static string? ReadActiveWeapon(CCSPlayerPawn pawn)
    {
        try
        {
            var active = pawn.WeaponServices?.ActiveWeapon.Value;
            if (active is null || !active.IsValid)
                return null;
            return active.DesignerName;
        }
        catch
        {
            return null;
        }
    }

    private static List<string> ReadInventory(CCSPlayerPawn pawn)
    {
        var names = new List<string>();
        try
        {
            var weapons = pawn.WeaponServices?.MyWeapons;
            if (weapons is null)
                return names;
            foreach (var handle in weapons)
            {
                try
                {
                    var wep = handle.Value;
                    if (wep is null || !wep.IsValid)
                        continue;
                    if (!string.IsNullOrWhiteSpace(wep.DesignerName))
                        names.Add(wep.DesignerName);
                }
                catch
                {
                    // skip slot
                }
            }
        }
        catch
        {
            // schema mismatch
        }

        return names;
    }
}
