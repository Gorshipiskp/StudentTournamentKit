using CounterStrikeSharp.API;

namespace STK.Bridge;

/// <summary>
/// Game entity reads must run on the server tick. Calling them from the
/// heartbeat task or the command HTTP thread corrupts the runtime and
/// kills the dedicated process when a player connects.
/// </summary>
internal static class GameThread
{
    public static bool Run(Action action, TimeSpan wait)
    {
        var done = new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
        try
        {
            Server.NextFrame(() =>
            {
                try
                {
                    action();
                    done.TrySetResult(true);
                }
                catch
                {
                    done.TrySetResult(false);
                }
            });
        }
        catch
        {
            return false;
        }

        return done.Task.Wait(wait) && done.Task.IsCompletedSuccessfully && done.Task.Result;
    }
}
