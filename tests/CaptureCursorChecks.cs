using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void CaptureCursorChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/capture-cursor.json");
        var root = fixture.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1;
        var frames = new HashSet<uint>();
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            byte[] output = ReplayCapture(c, out var ds); digest.AppendData(output);
            uint range = BitConverter.ToUInt32(ds, 0x1946), hotspot = BitConverter.ToUInt32(ds, 0x1965);
            frames.Add(range);
            Check(range == c.GetProperty("frames_raw").GetUInt32() && hotspot == c.GetProperty("hotspot_raw").GetUInt32(),
                $"C106 mode 6 range/hotspot match native case {count}");
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0)
                firstMismatch = count;
            count++;
        }
        Check(count == 18 && frames.SetEquals([0x2c0023u, 0x36002du, 0x11223344u]) && firstMismatch == -1,
            $"C106 18 cases include valid, invalid and unchanged cursors; first mismatch {firstMismatch}");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == root.GetProperty("results").GetProperty("sha256").GetString(),
            "C106 capture cursor, command bytes and sound match complete native handler");
    }
}
