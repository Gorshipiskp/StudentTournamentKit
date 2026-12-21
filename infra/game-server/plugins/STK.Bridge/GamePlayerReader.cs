using CounterStrikeSharp.API;
using CounterStrikeSharp.API.Core;

namespace STK.Bridge;

/// <summary>
/// Read connected CT/T pawns for GetSnapshot / heartbeat (CONTRACT players[]).
/// Fail-open: never throw out of GetSnapshot.
/// </summary>
public static class GamePlayerReader
{
    public static object[] Read(bool details = false)
    {
        var pawns = new List<PlayerRoster.Pawn>();
        try
        {
            foreach (var player in Utilities.GetPlayers())
            {
                var pawn = TryReadPawn(player, details);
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

    private static PlayerRoster.Pawn? TryReadPawn(CCSPlayerController? player, bool details)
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

            var bot = player.IsBot;
            var steam = bot ? null : player.AuthorizedSteamID?.SteamId64.ToString();
            if (steam == "0")
                steam = null;

            if (details)
            {
                var pawn = player.PlayerPawn.Value;
                if (pawn is { IsValid: true })
                {
                    var active = pawn.WeaponServices?.ActiveWeapon.Value;
                    var weapon = active is { IsValid: true } ? active.DesignerName : null;
                    return new PlayerRoster.Pawn(steam, name, teamNum, pawn.Health, pawn.ArmorValue,
                        pawn.ItemServices?.As<CCSPlayer_ItemServices>().HasHelmet ?? false,
                        player.InGameMoneyServices?.Account ?? 0, weapon, [],
                        player.PawnIsAlive && pawn.Health > 0, bot, true, player.Slot);
                }
            }

            return new PlayerRoster.Pawn(steam, name, teamNum, 0, 0, false, 0, null, [], true, bot, false, player.Slot);
        }
        catch
        {
            return null;
        }
    }
}
