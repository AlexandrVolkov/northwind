using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Replays tests/fixtures/campaign-flagfit.json (tools/verify_campaign_flagfit.py): LE:1 1A7AC, the push-apart of the flags of the campaign map.</summary>
    private void OriginalCampaignFlagFitChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/campaign-flagfit.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, moved = 0;
        var m = new byte[0x10000];
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            Array.Clear(m); BitConverter.GetBytes(0x400u).CopyTo(m, 0xb1bc);
            var recs = c.GetProperty("recs"); int n = recs.GetArrayLength(); m[0x400] = (byte)n; int at = 0x401;
            foreach (var r in recs.EnumerateArray())
            {
                BitConverter.GetBytes((uint)r.GetProperty("x").GetInt64()).CopyTo(m, at); BitConverter.GetBytes((uint)r.GetProperty("y").GetInt64()).CopyTo(m, at + 4);
                BitConverter.GetBytes((uint)r.GetProperty("h").GetInt64()).CopyTo(m, at + 0x14); at += 0x58;
            }
            var before = m.AsSpan(0x400, 1 + 0x58 * n).ToArray();
            OriginalCampaignFlagFit.Run(m, 100000);
            byte[] output = m.AsSpan(0x400, 1 + 0x58 * n).ToArray();
            if (!output.AsSpan().SequenceEqual(before)) moved++;
            digest.AppendData(output);
            string hex = Convert.ToHexStringLower(SHA256.HashData(output))[..10];
            if (hex != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        GD.Print($"Flag fit: first mismatch {firstMismatch}; {moved} cases moved flags");
        var summary = root.GetProperty("results").GetProperty("flagfit");
        Check(count == summary.GetProperty("case_count").GetInt32() && moved > 40, $"Campaign flag fit reference coverage ({count} cases, {moved} with moved flags)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Campaign map flag push-apart LE:1 1A7AC matches original x86");
    }
}
