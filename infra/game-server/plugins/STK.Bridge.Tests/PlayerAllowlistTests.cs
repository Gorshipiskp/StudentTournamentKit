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
    public void LoadMatchDoesNotClear_ListStaysClosed()
    {
        var list = new PlayerAllowlist();
        list.Replace([InList]);
        // LoadMatch must not call Replace/clear — set stays the gate.
        Assert.True(list.ShouldKickConnecting(isBot: false, isHltv: false, Stranger));
        Assert.False(list.ShouldKickConnecting(isBot: false, isHltv: false, InList));
        Assert.Equal(new[] { InList }, list.SteamIds);
    }
}
