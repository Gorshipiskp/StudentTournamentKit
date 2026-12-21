using Xunit;

namespace STK.Bridge.Tests;

public class PlayerRosterTests
{
    [Fact]
    public void BotCannotImpersonateAnAdmittedSteamId()
    {
        var pawn = new PlayerRoster.Pawn("76561202255233023", "Bot", 2, 42, 84,
            true, 1150, "weapon_glock", [], true, IsBot: true);
        var row = System.Text.Json.JsonSerializer.SerializeToElement(PlayerRoster.ToSnapshotPlayer(pawn));
        Assert.True(row.GetProperty("is_bot").GetBoolean());
        Assert.Null(row.GetProperty("steam_id").GetString());
        Assert.True(row.GetProperty("details").GetBoolean());
        Assert.Equal(42, row.GetProperty("hp").GetInt32());
    }

    [Fact]
    public void SnapshotReflectsObservedPauseAndResume()
    {
        var live = new MatchLiveState();
        live.ObservePause(true);
        live.ObservePause(null);
        Assert.Contains("\"paused\":true", System.Text.Json.JsonSerializer.Serialize(live.Snapshot("m", "s", 1)));
        live.ObservePause(false);
        Assert.False(live.Paused);
    }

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
                InventoryDesigners: ["weapon_hegrenade", "weapon_flashbang"],
                Alive: true));
        Assert.NotNull(row);
        var json = System.Text.Json.JsonSerializer.Serialize(row);
        Assert.Contains("\"steam_id\":\"76561198000000001\"", json);
        Assert.Contains("\"name\":\"Frost\"", json);
        Assert.Contains("\"side\":\"team_a\"", json);
        Assert.Contains("\"hp\":87", json);
        Assert.Contains("\"money\":4300", json);
        Assert.Contains("\"weapon\":\"m4a1\"", json);
        Assert.Contains("\"flash\"", json);
        Assert.DoesNotContain("\"nades\":[\"he\",\"flash\",\"ak47\"]", json);
    }

    [Fact]
    public void DisplayWeapon_PrefersBoughtRifleOverKnifeInHands()
    {
        Assert.Equal(
            "ak47",
            PlayerRoster.DisplayWeapon(
                "weapon_knife_t",
                ["weapon_knife_t", "weapon_glock", "weapon_ak47", "weapon_hegrenade"]));
        Assert.Equal(
            "awp",
            PlayerRoster.DisplayWeapon("weapon_ak47", ["weapon_ak47", "weapon_awp"]));
        Assert.Equal("usp_silencer", PlayerRoster.DisplayWeapon("weapon_usp_silencer", ["weapon_knife"]));
        Assert.Equal("", PlayerRoster.DisplayWeapon(null, []));
        Assert.Equal("glock", PlayerRoster.DisplayWeapon("weapon_glock", ["weapon_glock"]));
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
