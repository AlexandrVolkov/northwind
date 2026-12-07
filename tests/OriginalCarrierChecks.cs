using Godot;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    /// <summary>Replays tests/fixtures/carrier-986.json (tools/verify_carrier_986.py): ARMY__02.WRK 986, the carrier state 0.</summary>
    private void OriginalCarrierChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/carrier-986.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, hits = 0, orders = 0;
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            var r = new byte[0x50]; r[0x14] = (byte)c.GetProperty("f14").GetInt32(); BitConverter.GetBytes((ushort)c.GetProperty("f17").GetInt32()).CopyTo(r, 0x17);
            r[0x31] = (byte)c.GetProperty("f31").GetInt32(); r[0x2e] = (byte)c.GetProperty("f2e").GetInt32(); byte before = r[0x14];
            bool hit = OriginalCarrierRules.Step(r, (byte)c.GetProperty("bl").GetInt32(), out bool zf);
            if (hit) hits++; else if (r[0x14] != before) orders++;
            byte[] output = [hit ? (byte)1 : (byte)0, r[0x14], hit ? (byte)0 : zf ? (byte)1 : (byte)0];
            digest.AppendData(output);
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        GD.Print($"Carrier 986: first mismatch {firstMismatch}");
        var summary = root.GetProperty("results").GetProperty("unit");
        Check(count == summary.GetProperty("case_count").GetInt32() && hits > 50 && orders > 20, $"Carrier 986 reference coverage ({count} cases, {hits} hits, {orders} orders)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Carrier state 0 of ARMY__02.WRK matches original x86");
    }
}
