using Xunit;

namespace STK.Bridge.Tests;

public class BridgeIdentityTests
{
    [Theory]
    [InlineData("m_live")]
    [InlineData("m_live_cs2")]
    [InlineData("9187caf7-906d-4ee7-9f5e-ff9d4da22930")]
    [InlineData("srv_local")]
    public void AcceptsPlatformStyleIds(string raw)
    {
        Assert.True(BridgeIdentity.TryNormalizeId(raw, out var id, out var error));
        Assert.Equal(raw, id);
        Assert.Equal("", error);
    }

    [Theory]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("m live")]
    [InlineData("m/live")]
    [InlineData("http://x")]
    public void RejectsBadIds(string raw)
    {
        Assert.False(BridgeIdentity.TryNormalizeId(raw, out _, out var error));
        Assert.False(string.IsNullOrWhiteSpace(error));
    }

    [Fact]
    public void UpsertKeepsOtherJsonFields()
    {
        var path = Path.Combine(Path.GetTempPath(), $"stk-bridge-{Guid.NewGuid():N}.json");
        try
        {
            File.WriteAllText(path, """
                {
                  "PlatformUrl": "http://127.0.0.1:8000",
                  "WebhookSecret": "keep_me",
                  "MatchId": "old",
                  "CommandListenPort": 27099
                }
                """);
            BridgeIdentity.UpsertStringFields(path, new Dictionary<string, string> { ["MatchId"] = "m_new" });
            var text = File.ReadAllText(path);
            Assert.Contains("m_new", text);
            Assert.Contains("keep_me", text);
            Assert.Contains("27099", text);
            Assert.DoesNotContain("\"old\"", text);
        }
        finally
        {
            if (File.Exists(path))
                File.Delete(path);
        }
    }
}

public class PlayerAllowlistRconTests
{
    [Fact]
    public void AddAppliesGate()
    {
        var list = new PlayerAllowlist();
        list.Add("76561198000000000");
        Assert.True(list.Applied);
        Assert.False(list.ShouldKickConnecting(false, false, "76561198000000000"));
        Assert.True(list.ShouldKickConnecting(false, false, "76561198000000099"));
    }

    [Fact]
    public void ClearAndOpenStopsKick()
    {
        var list = new PlayerAllowlist();
        list.Replace(["76561198000000000"]);
        list.ClearAndOpen();
        Assert.False(list.Applied);
        Assert.False(list.ShouldKickConnecting(false, false, "76561198000000099"));
        Assert.Empty(list.SteamIds);
    }
}
