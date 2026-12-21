using System.Net;
using System.Text;
using Xunit;

namespace STK.Bridge.Tests;

public sealed class CommandAuthTests
{
    [Fact]
    public void RealSecretRejectsAMissingSignature()
    {
        var ok = CommandAuth.Allow(IPAddress.Parse("203.0.113.8"), "for-test-only-random-secret", null, Encoding.UTF8.GetBytes("{}"));
        Assert.False(ok);
    }

    [Fact]
    public void RealSecretAcceptsTheBodySignature()
    {
        var body = Encoding.UTF8.GetBytes("{\"type\":\"PauseMatch\"}");
        var header = WebhookClient.SignBody("for-test-only-random-secret", body);
        var ok = CommandAuth.Allow(IPAddress.Parse("203.0.113.8"), "for-test-only-random-secret", header, body);
        Assert.True(ok);
    }

    [Fact]
    public void PlaceholderSecretCannotOperateTheServer()
    {
        var body = Encoding.UTF8.GetBytes("{}");
        Assert.False(CommandAuth.Allow(IPAddress.Loopback, "change_me", null, body));
        Assert.False(CommandAuth.Allow(IPAddress.Parse("203.0.113.8"), "change_me", null, body));
        Assert.False(CommandAuth.Allow(null, "change_me", null, body));
    }
}
