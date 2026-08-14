using Xunit;

namespace STK.Bridge.Tests;

public class PlayerRosterTests
{
    [Fact]
    public void CtMapsToTeamA_TToTeamB_SpectatorSkipped()
    {
        Assert.Equal("team_a", PlayerRoster.SideFromTeamNum(3));
        Assert.Equal("team_b", PlayerRoster.SideFromTeamNum(2));
        Assert.Null(PlayerRoster.SideFromTeamNum(1));
        Assert.Null(PlayerRoster.SideFromTeamNum(0));
    }

    [Fact]
    public void SnapshotPlayer_HasContractFields_AndNades()
    {
        var row = PlayerRoster.ToSnapshotPlayer(
            new PlayerRoster.Pawn(
                "76561198000000001",
                "Frost",
                TeamNum: 3,
                Hp: 87,
                Armor: 100,
                Helmet: true,
                Money: 4300,
                WeaponDesigner: "weapon_m4a1",
                InventoryDesigners: ["weapon_hegrenade", "weapon_flashbang", "weapon_ak47"],
                Alive: true));
        Assert.NotNull(row);
        var json = System.Text.Json.JsonSerializer.Serialize(row);
        Assert.Contains("\"steam_id\":\"76561198000000001\"", json);
        Assert.Contains("\"name\":\"Frost\"", json);
        Assert.Contains("\"side\":\"team_a\"", json);
        Assert.Contains("\"hp\":87", json);
        Assert.Contains("\"money\":4300", json);
        Assert.Contains("\"weapon\":\"m4a1\"", json);
        Assert.Contains("\"he\"", json);
        Assert.Contains("\"flash\"", json);
        Assert.DoesNotContain("ak47", json[json.IndexOf("nades", StringComparison.Ordinal)..]);
    }

    [Fact]
    public void EmptyNameOrSpec_NotInSnapshot()
    {
        Assert.Null(
            PlayerRoster.ToSnapshotPlayer(
                new PlayerRoster.Pawn(null, " ", 3, 100, 0, false, 0, null, [], true)));
        Assert.Null(
            PlayerRoster.ToSnapshotPlayer(
                new PlayerRoster.Pawn("1", "Spec", 1, 100, 0, false, 0, null, [], true)));
    }

    [Fact]
    public void ToSnapshotPlayers_DropsInvalid_KeepsCtAndT()
    {
        var rows = PlayerRoster.ToSnapshotPlayers(
        [
            new PlayerRoster.Pawn("a", "CT", 3, 100, 0, false, 800, "weapon_usp_silencer", [], true),
            new PlayerRoster.Pawn("b", "T", 2, 0, 0, false, 0, "weapon_glock", ["weapon_molotov"], false),
            new PlayerRoster.Pawn("c", "Cam", 1, 100, 0, false, 0, null, [], true),
        ]);
        Assert.Equal(2, rows.Length);
    }
}
