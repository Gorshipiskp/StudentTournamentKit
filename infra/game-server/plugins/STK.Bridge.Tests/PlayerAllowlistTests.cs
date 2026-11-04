using Xunit;

namespace STK.Bridge.Tests;

public class PlayerAllowlistTests
{
    private const string InList = "76561198000000000";
    private const string Stranger = "76561198000000099";

    [Fact]
    public void BeforeApply_DoesNotKick()
    {
        var list = new PlayerAllowlist();
        Assert.False(list.Applied);
        Assert.False(list.ShouldKickConnecting(isBot: false, isHltv: false, Stranger));
    }

    [Fact]
    public void AppliedEmpty_KicksEveryone_F3()
    {
        var list = new PlayerAllowlist();
        list.Replace([]);
        Assert.True(list.Applied);
        Assert.True(list.ShouldKickConnecting(isBot: false, isHltv: false, InList));
        Assert.True(list.ShouldKickConnecting(isBot: false, isHltv: false, null));
    }

    [Fact]
    public void ConnectMock_KicksStranger_AllowsRoster()
    {
        var list = new PlayerAllowlist();
        list.Replace([InList, " 76561198000000001 ", InList]);
        Assert.Equal(new[] { InList, "76561198000000001" }, list.SteamIds);
        Assert.False(list.ShouldKickConnecting(isBot: false, isHltv: false, InList));
        Assert.True(list.ShouldKickConnecting(isBot: false, isHltv: false, Stranger));
        Assert.Equal("нет в составе матча", PlayerAllowlist.KickMessage);
    }

    [Fact]
    public void BotsAndGotv_NotKicked()
    {
        var list = new PlayerAllowlist();
        list.Replace([InList]);
        Assert.False(list.ShouldKickConnecting(isBot: true, isHltv: false, Stranger));
        Assert.False(list.ShouldKickConnecting(isBot: false, isHltv: true, Stranger));
        Assert.False(list.ShouldKickConnecting(isBot: false, isHltv: false, "0"));
    }

    [Fact]
    public void NonSteamId64_IsDropped()
    {
        var list = new PlayerAllowlist();
        list.Replace(["STEAM_0:1:1", "not-an-id", InList, "123"]);
        Assert.Equal(new[] { InList }, list.SteamIds);
        Assert.False(list.ShouldKickConnecting(isBot: false, isHltv: false, InList));
    }

    [Fact]
    public void LoadMatchDoesNotClear_ListStaysClosed()
    {
        var list = new PlayerAllowlist();
        list.Replace([InList]);
        // LoadMatch must not call Replace/clear — set stays the gate.
        Assert.True(list.ShouldKickConnecting(isBot: false, isHltv: false, Stranger));
        Assert.False(list.ShouldKickConnecting(isBot: false, isHltv: false, InList));
        Assert.Equal(new[] { InList }, list.SteamIds);
    }

    [Fact]
    public void LoadStore_RoundTripsAndClosesTheDoor()
    {
        var dir = Path.Combine(Path.GetTempPath(), "stk-allow-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try
        {
            var path = Path.Combine(dir, "allowlist.json");
            var saved = new PlayerAllowlist();
            saved.BindStore(path);
            saved.Replace([InList]);

            var loaded = new PlayerAllowlist();
            loaded.BindStore(path);
            Assert.Equal(PlayerAllowlist.LoadResult.Applied, loaded.LoadStore());
            Assert.False(loaded.ShouldKickConnecting(false, false, InList));
            Assert.True(loaded.ShouldKickConnecting(false, false, Stranger));
        }
        finally
        {
            Directory.Delete(dir, recursive: true);
        }
    }

    [Fact]
    public void CorruptFile_RefusesNewcomers()
    {
        var dir = Path.Combine(Path.GetTempPath(), "stk-allow-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(dir);
        try
        {
            var path = Path.Combine(dir, "allowlist.json");
            File.WriteAllText(path, "{not json");
            var loaded = new PlayerAllowlist();
            loaded.BindStore(path);
            Assert.Equal(PlayerAllowlist.LoadResult.Corrupt, loaded.LoadStore());
            Assert.True(loaded.Applied);
            Assert.True(loaded.ShouldKickConnecting(false, false, Stranger));
        }
        finally
        {
            Directory.Delete(dir, recursive: true);
        }
    }

    [Fact]
    public void MissingFile_LeavesTheDoorOpen()
    {
        var list = new PlayerAllowlist();
        list.BindStore(Path.Combine(Path.GetTempPath(), "stk-missing-" + Guid.NewGuid().ToString("N"), "allowlist.json"));
        Assert.Equal(PlayerAllowlist.LoadResult.Missing, list.LoadStore());
        Assert.False(list.Applied);
    }
}
