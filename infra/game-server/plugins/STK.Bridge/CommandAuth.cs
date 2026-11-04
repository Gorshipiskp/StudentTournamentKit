using System.Net;
using System.Security.Cryptography;
using System.Text;

namespace STK.Bridge;

/// <summary>
/// Commands are accepted with the same shared secret as game events.
/// A placeholder secret works only from this machine.
/// </summary>
public static class CommandAuth
{
    public static bool Allow(IPAddress? remote, string? secret, string? signatureHeader, byte[] body)
    {
        if (HasRealSecret(secret))
            return SignatureMatches(secret!, signatureHeader, body);
        return remote is not null && IPAddress.IsLoopback(remote);
    }

    public static bool HasRealSecret(string? secret)
    {
        if (string.IsNullOrWhiteSpace(secret))
            return false;
        return !string.Equals(secret.Trim(), "change_me", StringComparison.Ordinal);
    }

    public static bool SignatureMatches(string secret, string? signatureHeader, byte[] body)
    {
        if (string.IsNullOrWhiteSpace(signatureHeader))
            return false;
        var expected = WebhookClient.SignBody(secret, body);
        var got = Normalize(signatureHeader);
        if (got.Length != expected.Length)
            return false;
        return CryptographicOperations.FixedTimeEquals(
            Encoding.UTF8.GetBytes(expected),
            Encoding.UTF8.GetBytes(got));
    }

    public static string Normalize(string header)
    {
        var got = header.Trim();
        const string prefix = "sha256=";
        if (got.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
            return prefix + got[prefix.Length..].ToLowerInvariant();
        return got;
    }
}
