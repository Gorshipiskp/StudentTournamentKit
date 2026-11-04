using Xunit;

namespace STK.Bridge.Tests;

public class RoundKillTrackerTests
{
    [Fact]
    public void Note_CountsPerAttacker_AndAceAtFive()
    {
        var t = new RoundKillTracker();
        Assert.Equal(1, t.Note("ash"));
        Assert.Equal(2, t.Note("ash"));
        Assert.Equal(1, t.Note("frost"));
        Assert.Equal(3, t.Note("ash"));
        Assert.Equal(4, t.Note("ash"));
        Assert.Equal(5, t.Note("ash"));
    }

    [Fact]
    public void BlankKey_IsIgnored()
    {
        var t = new RoundKillTracker();
        Assert.Equal(0, t.Note(null));
        Assert.Equal(0, t.Note("  "));
    }

    [Fact]
    public void Reset_ClearsRound()
    {
        var t = new RoundKillTracker();
        t.Note("ash");
        t.Reset();
        Assert.Equal(1, t.Note("ash"));
    }
}
