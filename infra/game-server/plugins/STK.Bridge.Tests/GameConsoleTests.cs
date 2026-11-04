using Xunit;

namespace STK.Bridge.Tests;

public sealed class GameConsoleTests
{
    [Fact]
    public void PauseResumeAndForfeitAreFixedLines()
    {
        Assert.True(GameConsole.TryBuild("PauseMatch", null, out var pause, out _));
        Assert.Equal("mp_pause_match", pause);
        Assert.True(GameConsole.TryBuild("ResumeMatch", null, out var resume, out _));
        Assert.Equal("mp_unpause_match", resume);
        Assert.True(GameConsole.TryBuild("ForfeitMatch", null, out var forfeit, out _));
        Assert.Equal("mp_pause_match", forfeit);
    }

    [Fact]
    public void LoadMatchAcceptsOnlyAMapToken()
    {
        Assert.True(GameConsole.TryBuild("LoadMatch", "de_Mirage", out var command, out _));
        Assert.Equal("changelevel de_mirage", command);
        Assert.False(GameConsole.TryBuild("LoadMatch", "de_mirage; quit", out _, out var error));
        Assert.Equal("map_name", error);
        Assert.False(GameConsole.TryBuild("LoadMatch", null, out _, out error));
        Assert.Equal("map_name", error);
        Assert.False(GameConsole.TryBuild("LoadMatch", "a", out _, out error));
        Assert.Equal("map_name", error);
    }
}
