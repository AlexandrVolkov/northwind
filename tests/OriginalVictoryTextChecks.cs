using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Replays tests/fixtures/victory-text.json (tools/verify_victory_text.py): LE:1 1CCCD, the statistics texts of the victory screen.</summary>
    private void OriginalVictoryTextChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/victory-text.json");
        var root = reference.RootElement;
        var buffers = root.GetProperty("buffers").EnumerateArray().Select(b => b.GetInt32()).ToArray();
        var initial = buffers.Select(b => Convert.FromHexString(root.GetProperty("le3_initial").GetProperty("0x" + b.ToString("x")).GetString()!)).ToArray();
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            var ds = new byte[0x10000];
            for (int i = 0; i < buffers.Length; i++) initial[i].CopyTo(ds, buffers[i]);
            Convert.FromHexString(c.GetProperty("totals").GetString()!).CopyTo(ds, 0xf800 + 0x22);
            OriginalVictoryText.Fill(ds, c.GetProperty("empty").GetBoolean() ? 0 : 0xf800);
            var output = buffers.SelectMany(b => ds.AsSpan(b, 0x100).ToArray()).ToArray();
            digest.AppendData(output);
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        GD.Print($"Victory texts: first mismatch {firstMismatch}");
        var summary = root.GetProperty("results").GetProperty("victory");
        Check(count == summary.GetProperty("case_count").GetInt32() && Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(),
            $"The statistics texts of the victory screen (LE:1 1CCCD) match original x86 ({count} cases)");
        var t = new byte[0x22]; BitConverter.GetBytes(1234).CopyTo(t, 0); BitConverter.GetBytes(-5).CopyTo(t, 4); t[0x15] = 200;
        var texts = OriginalVictoryText.Texts(t);
        Check(texts[0] == "Золота  1234" && texts[2] == "Металла -5" && texts[8] == "Уничтожено поселений варваров 200" && texts[1] == "Леса    0", $"The texts read as the screen shows them ({string.Join(" | ", texts)})");
    }
}
