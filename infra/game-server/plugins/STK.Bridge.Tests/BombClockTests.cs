using Xunit;

namespace STK.Bridge.Tests;

public class BombClockTests
{
    [Fact]
    public void ReadsServerClockAndUnknownSite()
    {
        Assert.Equal(new BombClock(true, "B", 24, 35), BombClock.Measure(true, 1, 66, 42, 35));
        Assert.Null(BombClock.Measure(true, 50, 66, 42, 35).site);
        Assert.False(BombClock.Measure(true, 0, 42, 44, 35).active);
        Assert.False(BombClock.Measure(false, 0, 60, 44, 35).active);
        Assert.False(BombClock.Measure(true, 0, float.NaN, 44, 35).active);
    }
}
