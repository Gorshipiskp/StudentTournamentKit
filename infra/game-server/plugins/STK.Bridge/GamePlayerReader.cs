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

            // Name and side only. Reading the pawn, weapons, or money on this
            // game build aborts the dedicated process inside the runtime.
            var alive = true;

            return new PlayerRoster.Pawn(
                steam,
                name,
                teamNum,
                0,
                0,
                false,
                0,
                null,
                [],
                alive);
        }
        catch
        {
            return null;
        }
    }
}
