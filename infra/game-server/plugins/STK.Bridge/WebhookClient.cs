using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Logging;

namespace STK.Bridge;

/// <summary>
/// POST normalized events to Platform with HMAC (CONTRACT §2–3).
/// </summary>
public sealed class WebhookClient
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        DefaultIgnoreCondition = JsonIgnoreCondition.WhenWritingNull,
        WriteIndented = false,
    };

    // Concurrent HTTP requests could deliver a later heartbeat before a round result.
    private readonly SemaphoreSlim _delivery = new(1, 1);
    private readonly StkBridgeConfig _config;
    private readonly SequenceCounter _sequence;
    private readonly HttpClient _http;
    private readonly ILogger? _logger;

    public WebhookClient(
        StkBridgeConfig config,
        SequenceCounter sequence,
        ILogger? logger = null,
        HttpClient? http = null)
    {
        _config = config;
        _sequence = sequence;
        _logger = logger;
        _http = http ?? new HttpClient(new HttpClientHandler { AllowAutoRedirect = false }) { Timeout = TimeSpan.FromSeconds(5) };
    }

    public async Task<bool> EmitAsync(
        string type,
        object payload,
        string? correlationId = null,
        CancellationToken ct = default)
    {
        var eventId = Guid.NewGuid().ToString();
        var matchId = _config.MatchId;
        var sequence = _sequence.Next();
        var evt = new Dictionary<string, object?>
        {
            ["event_id"] = eventId,
            ["sequence"] = sequence,
            ["server_id"] = _config.ServerId,
            ["match_id"] = matchId,
            ["type"] = type,
            ["timestamp"] = DateTime.UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ"),
            ["correlation_id"] = correlationId,
            ["payload"] = payload,
        };

        var raw = JsonSerializer.SerializeToUtf8Bytes(evt, JsonOptions);
        var signature = SignBody(_config.WebhookSecret, raw);

        if (!await _delivery.WaitAsync(TimeSpan.FromSeconds(8), ct).ConfigureAwait(false))
            return false; // The receiver will detect the sequence gap and request verification.
        try
        {
            for (var attempt = 1; attempt <= 3; attempt++)
            {
                if (_config.MatchId != matchId) return false;
                using var req = new HttpRequestMessage(HttpMethod.Post, _config.EventsUrl);
                req.Content = new ByteArrayContent(raw);
                req.Content.Headers.TryAddWithoutValidation("Content-Type", "application/json");
                req.Headers.TryAddWithoutValidation("X-STK-Signature", signature);
                req.Headers.TryAddWithoutValidation("X-STK-Event-Id", eventId);
                req.Headers.TryAddWithoutValidation("X-STK-Protocol-Version", _config.ProtocolVersion);

                try
                {
                    using var resp = await _http.SendAsync(req, ct).ConfigureAwait(false);
                    if (resp.IsSuccessStatusCode)
                    {
                        _logger?.LogDebug(
                            "webhook ok type={Type} sequence={Sequence} status={Status} attempt={Attempt}",
                            type,
                            sequence,
                            (int)resp.StatusCode,
                            attempt);
                        return true;
                    }

                    var status = (int)resp.StatusCode;
                    var bodyPreview = await ReadPreviewAsync(resp, ct).ConfigureAwait(false);
                    var retry = status == 408 || status == 429 || status >= 500;
                    _logger?.LogWarning(
                        "webhook failed type={Type} sequence={Sequence} url={Url} status={Status} attempt={Attempt} retry={Retry} body={Body}",
                        type,
                        sequence,
                        _config.EventsUrl,
                        status,
                        attempt,
                        retry,
                        bodyPreview);
                    if (!retry || attempt == 3)
                        return false;
                }
                catch (Exception ex) when (ex is not OperationCanceledException)
                {
                    _logger?.LogWarning(
                        ex,
                        "webhook transport error type={Type} sequence={Sequence} url={Url} attempt={Attempt}",
                        type,
                        sequence,
                        _config.EventsUrl,
                        attempt);
                    if (attempt == 3)
                        return false;
                }

                await Task.Delay(attempt == 1 ? 250 : 750, ct).ConfigureAwait(false);
            }

            return false;
        }
        catch (OperationCanceledException)
        {
            return false;
        }
        finally
        {
            _delivery.Release();
        }
    }

    public static string SignBody(string secret, byte[] rawBody)
    {
        var key = Encoding.UTF8.GetBytes(secret);
        var hash = HMACSHA256.HashData(key, rawBody);
        return "sha256=" + Convert.ToHexString(hash).ToLowerInvariant();
    }

    private static async Task<string> ReadPreviewAsync(HttpResponseMessage resp, CancellationToken ct)
    {
        try
        {
            var bodyPreview = await resp.Content.ReadAsStringAsync(ct).ConfigureAwait(false);
            return bodyPreview.Length > 200 ? bodyPreview[..200] : bodyPreview;
        }
        catch
        {
            return "";
        }
    }
}
