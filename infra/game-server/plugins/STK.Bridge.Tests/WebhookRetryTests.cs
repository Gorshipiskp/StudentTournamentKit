using System.Net;
using System.Text.Json;
using Xunit;

namespace STK.Bridge.Tests;

public sealed class WebhookRetryTests
{
    [Fact]
    public async Task SameEventIsSentAgainAfterServerError()
    {
        var handler = new ScriptHandler(HttpStatusCode.ServiceUnavailable, HttpStatusCode.ServiceUnavailable, HttpStatusCode.OK);
        var http = new HttpClient(handler);
        var seq = new SequenceCounter();
        var client = new WebhookClient(Config(), seq, http: http);

        var ok = await client.EmitAsync("round_end", new { round = 1 });

        Assert.True(ok);
        Assert.Equal(3, handler.Bodies.Count);
        Assert.Equal(1, seq.Current);
        var ids = handler.Bodies.Select(BodyEventId).Distinct().ToArray();
        Assert.Single(ids);
    }

    [Fact]
    public async Task BadRequestIsNotRetried()
    {
        var handler = new ScriptHandler(HttpStatusCode.Unauthorized);
        var http = new HttpClient(handler);
        var client = new WebhookClient(Config(), new SequenceCounter(), http: http);

        var ok = await client.EmitAsync("round_end", new { round = 1 });

        Assert.False(ok);
        Assert.Single(handler.Bodies);
    }

    [Fact]
    public async Task TransportFailureGivesUp()
    {
        var http = new HttpClient(new ThrowHandler());
        var seq = new SequenceCounter();
        var client = new WebhookClient(Config(), seq, http: http);

        var ok = await client.EmitAsync("heartbeat", new { });

        Assert.False(ok);
        Assert.Equal(1, seq.Current);
    }

    [Fact]
    public void SequenceSurvivesRestart()
    {
        var dir = Directory.CreateTempSubdirectory();
        var path = Path.Combine(dir.FullName, "sequence.txt");
        var first = new SequenceCounter(persistPath: path);
        first.Next();
        first.Next();

        var second = new SequenceCounter(persistPath: path);
        Assert.Equal(2, second.Current);
        Assert.Equal(3, second.Next());
    }

    private static StkBridgeConfig Config() => new()
    {
        PlatformUrl = "http://127.0.0.1:9",
        WebhookSecret = "secret",
        MatchId = "m1",
        ServerId = "srv",
    };

    private static string BodyEventId(byte[] body)
    {
        using var doc = JsonDocument.Parse(body);
        return doc.RootElement.GetProperty("event_id").GetString() ?? "";
    }

    private sealed class ScriptHandler : HttpMessageHandler
    {
        private readonly Queue<HttpStatusCode> _codes;
        public List<byte[]> Bodies { get; } = new();

        public ScriptHandler(params HttpStatusCode[] codes) => _codes = new Queue<HttpStatusCode>(codes);

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Bodies.Add(await request.Content!.ReadAsByteArrayAsync(cancellationToken));
            var code = _codes.Count > 0 ? _codes.Dequeue() : HttpStatusCode.OK;
            return new HttpResponseMessage(code) { Content = new StringContent("{}") };
        }
    }

    private sealed class ThrowHandler : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
            => throw new HttpRequestException("connection reset");
    }
}
