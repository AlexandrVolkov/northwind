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
        using var returnDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int returned = 0, returnMismatch = -1, drops = 0;
        foreach (var c in root.GetProperty("return_cases").EnumerateArray())
        {
            var r = new byte[0x50]; r[0] = (byte)c.GetProperty("f0").GetInt32(); r[0x0e] = (byte)c.GetProperty("f0e").GetInt32(); r[0x14] = (byte)c.GetProperty("f14").GetInt32(); r[0x15] = (byte)c.GetProperty("f15").GetInt32();
            r[0x25] = (byte)c.GetProperty("f25").GetInt32(); r[0x31] = (byte)c.GetProperty("f31").GetInt32(); BitConverter.GetBytes(c.GetProperty("x").GetUInt32()).CopyTo(r, 4); BitConverter.GetBytes(c.GetProperty("y").GetUInt32()).CopyTo(r, 8);
            var log = new List<byte>();
            OriginalCarrierRules.Return(r, bl => { log.Add((byte)'I'); log.Add(bl); log.Add(0); log.Add(r[0x0e]); log.Add(1); },
                (al, type, x, y) => { drops++; log.Add((byte)'E'); log.Add(al); log.Add(type); log.Add(1); log.AddRange(BitConverter.GetBytes(x)); log.AddRange(BitConverter.GetBytes(y)); });
            byte[] output = [.. log, .. r, 0, 1];
            returnDigest.AppendData(output);
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && returnMismatch < 0) returnMismatch = returned;
            returned++;
        }
        GD.Print($"Carrier 9B2: first mismatch {returnMismatch}");
        var back = root.GetProperty("results").GetProperty("return");
        Check(returned == back.GetProperty("case_count").GetInt32() && drops > 50, $"Carrier return 9B2 reference coverage ({returned} cases, {drops} cargo drops)");
        Check(Convert.ToHexStringLower(returnDigest.GetHashAndReset()) == back.GetProperty("sha256").GetString(), "Carrier return to the worker (9B2) of ARMY__02.WRK matches original x86");
        using var oreDigest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int oreReturned = 0, oreMismatch = -1, oreDrops = 0;
        foreach (var c in root.GetProperty("ore_return_cases").EnumerateArray())
        {
            var r = new byte[0x50]; r[0] = (byte)c.GetProperty("f0").GetInt32(); r[0x0e] = (byte)c.GetProperty("f0e").GetInt32(); r[0x14] = (byte)c.GetProperty("f14").GetInt32(); r[0x15] = (byte)c.GetProperty("f15").GetInt32();
            r[0x25] = (byte)c.GetProperty("f25").GetInt32(); r[0x31] = (byte)c.GetProperty("f31").GetInt32(); BitConverter.GetBytes(c.GetProperty("x").GetUInt32()).CopyTo(r, 4); BitConverter.GetBytes(c.GetProperty("y").GetUInt32()).CopyTo(r, 8);
            var log = new List<byte>();
            OriginalCarrierRules.Return(r, bl => { log.Add((byte)'I'); log.Add(bl); log.Add(0); log.Add(r[0x0e]); log.Add(1); },
                (al, type, x, y) => { oreDrops++; log.Add((byte)'E'); log.Add(al); log.Add(type); log.Add(1); log.AddRange(BitConverter.GetBytes(x)); log.AddRange(BitConverter.GetBytes(y)); }, true);
            byte[] output = [.. log, .. r, 0, 1];
            oreDigest.AppendData(output);
            if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && oreMismatch < 0) oreMismatch = oreReturned;
            oreReturned++;
        }
        GD.Print($"Carrier A9B: first mismatch {oreMismatch}");
        var oreBack = root.GetProperty("results").GetProperty("ore_return");
        Check(oreReturned == oreBack.GetProperty("case_count").GetInt32() && oreDrops > 50, $"Carrier ore return A9B reference coverage ({oreReturned} cases, {oreDrops} cargo oreDrops)");
        Check(Convert.ToHexStringLower(oreDigest.GetHashAndReset()) == oreBack.GetProperty("sha256").GetString(), "Carrier return to the worker (A9B) of ARMY__02.WRK matches original x86");
        // The inline tables of the unit steps (ARMY__02.WRK 965, A54, 88F; data from the module): the handler lists of the port have the same entries.
        uint Handler(JsonElement e) => e[0].GetString() switch { "empty" => 0xffff0000u, "own" => 0xf0000986u, _ => e[1].GetUInt32() == 0x86b6 ? 0xf00086b6u : e[1].GetUInt32() };
        foreach (var (name, expected) in new[] { ("timber_carrier_965", Skirmish.CarrierHandlers), ("ore_carrier_a54", Skirmish.OreCarrierHandlers), ("worker_88f", Skirmish.WorkerHandlers) })
        {
            var table = root.GetProperty("tables").GetProperty(name).EnumerateArray().Select(Handler).ToArray();
            Check(table.Length == 6 && table.SequenceEqual(expected.Take(6)), $"The handler table {name} of the port matches the inline table of ARMY__02.WRK ({string.Join(' ', table.Select(h => h.ToString("X")))})");
        }
        GD.Print($"Carrier 986: first mismatch {firstMismatch}");
        var summary = root.GetProperty("results").GetProperty("unit");
        Check(count == summary.GetProperty("case_count").GetInt32() && hits > 50 && orders > 20, $"Carrier 986 reference coverage ({count} cases, {hits} hits, {orders} orders)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Carrier state 0 of ARMY__02.WRK matches original x86");
    }
}
