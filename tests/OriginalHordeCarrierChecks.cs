using Godot;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    /// <summary>Replays tests/fixtures/carrier-bd1.json (tools/verify_carrier_bd1.py): the state 0 of the horde's carriers (ARMY__01.WRK BD1 / C9E), their return to the worker (BE9 / CB0) and the inline
    /// handler tables of A77, B4F and C1C (G29).</summary>
    private void OriginalHordeCarrierChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/carrier-bd1.json");
        var root = reference.RootElement;
        foreach (var name in new[] { "timber_zero", "ore_zero" })
        {
            using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            int count = 0, mismatch = -1, hits = 0;
            foreach (var c in root.GetProperty("cases").EnumerateArray().Where(c => c.GetProperty("kind").GetString() == name))
            {
                var r = new byte[0x50]; r[0x14] = (byte)c.GetProperty("f14").GetInt32(); BitConverter.GetBytes((ushort)c.GetProperty("f17").GetInt32()).CopyTo(r, 0x17);
                r[0x31] = (byte)c.GetProperty("f31").GetInt32(); r[0x2e] = (byte)c.GetProperty("f2e").GetInt32();
                bool hit = OriginalCarrierRules.Step(r, (byte)c.GetProperty("bl").GetInt32(), out bool zf, horde: true);
                if (hit) hits++;
                byte[] output = [hit ? (byte)1 : (byte)0, r[0x14], hit ? (byte)0 : zf ? (byte)1 : (byte)0, .. r];
                digest.AppendData(output);
                if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && mismatch < 0) mismatch = count;
                count++;
            }
            var summary = root.GetProperty("results").GetProperty(name);
            Check(count == summary.GetProperty("case_count").GetInt32() && hits > 50, $"Horde carrier {name}: coverage ({count} cases, {hits} hits)");
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), $"Horde carrier {name} of ARMY__01.WRK matches original x86 (first mismatch {mismatch})");
        }
        foreach (var (name, ore) in new[] { ("timber_return", false), ("ore_return", true) })
        {
            using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            int count = 0, mismatch = -1, drops = 0;
            foreach (var c in root.GetProperty("cases").EnumerateArray().Where(c => c.GetProperty("kind").GetString() == name))
            {
                var r = new byte[0x50]; r[0] = (byte)c.GetProperty("f0").GetInt32(); r[0x0e] = (byte)c.GetProperty("f0e").GetInt32(); r[0x14] = (byte)c.GetProperty("f14").GetInt32(); r[0x15] = (byte)c.GetProperty("f15").GetInt32();
                r[0x25] = (byte)c.GetProperty("f25").GetInt32(); r[0x31] = (byte)c.GetProperty("f31").GetInt32(); BitConverter.GetBytes(c.GetProperty("x").GetUInt32()).CopyTo(r, 4); BitConverter.GetBytes(c.GetProperty("y").GetUInt32()).CopyTo(r, 8);
                var log = new List<byte>();
                OriginalCarrierRules.Return(r, bl => { log.Add((byte)'I'); log.Add(bl); log.Add(0); log.Add(r[0x0e]); log.Add(1); },
                    (al, type, x, y) => { drops++; log.Add((byte)'E'); log.Add(al); log.Add(type); log.Add(1); log.AddRange(BitConverter.GetBytes(x)); log.AddRange(BitConverter.GetBytes(y)); }, ore, horde: true);
                byte[] output = [.. log, .. r, 0, 1];
                digest.AppendData(output);
                if (Convert.ToHexStringLower(SHA256.HashData(output))[..10] != c.GetProperty("sha256_prefix").GetString() && mismatch < 0) mismatch = count;
                count++;
            }
            var summary = root.GetProperty("results").GetProperty(name);
            Check(count == summary.GetProperty("case_count").GetInt32() && drops > 50, $"Horde carrier {name}: coverage ({count} cases, {drops} cargo drops)");
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), $"Horde carrier {name} (BE9 / CB0) of ARMY__01.WRK matches original x86 (first mismatch {mismatch})");
        }
        // The inline tables (ARMY__01.WRK AE6, BB0, C7D): the handler lists of the port have the same entries (the own state 0 of both carriers is the pseudo address of BD1).
        uint Handler(JsonElement e) => e[0].GetString() switch { "empty" => 0xffff0000u, "own" => 0xf0000bd1u, _ => e[1].GetUInt32() == 0x86b6 ? 0xf00086b6u : e[1].GetUInt32() };
        foreach (var (name, expected) in new[] { ("worker_ae6", Skirmish.HordeWorkerHandlers), ("timber_carrier_bb0", Skirmish.HordeCarrierHandlers), ("ore_carrier_c7d", Skirmish.HordeOreCarrierHandlers) })
        {
            var table = root.GetProperty("tables").GetProperty(name).EnumerateArray().Select(Handler).ToArray();
            Check(table.Length == 6 && table.SequenceEqual(expected.Take(6)), $"The handler table {name} of the port matches the inline table of ARMY__01.WRK ({string.Join(' ', table.Select(h => h.ToString("X")))})");
        }
    }
}
