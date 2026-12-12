using System.Security.Cryptography;
using System.Text.Json;
using Godot;
using Northwind;

public partial class TestRunner
{
    /// <summary>Replays tests/fixtures/name-lookup.json (tools/verify_name_lookup.py): LE:1 19799, the search of a name in the pages of records.</summary>
    private void OriginalNameLookupChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/name-lookup.json");
        var root = reference.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        int count = 0, firstMismatch = -1, found = 0;
        var m = new byte[0x500000];
        foreach (var c in root.GetProperty("cases").EnumerateArray())
        {
            Array.Clear(m, 0, 0x10000); Array.Clear(m, 0x400000, 0x2000); Array.Clear(m, 0x410000, 0x100);
            for (int ch = 0; ch < 256; ch++) m[0xacbc + ch] = (byte)((ch >= 65 && ch <= 90) || (ch >= 97 && ch <= 122) ? ch ^ 0x20 : ch);
            Convert.FromHexString(c.GetProperty("blob").GetString()!).CopyTo(m, 0x400000);
            var name = Convert.FromHexString(c.GetProperty("name").GetString()!); name.CopyTo(m, 0x410000); m[0x410000 + name.Length] = 0xff;
            BitConverter.GetBytes(0x400000u).CopyTo(m, 0x9fa1); BitConverter.GetBytes((uint)c.GetProperty("pages").GetInt32()).CopyTo(m, 0x9fa5);
            uint eax = (uint)c.GetProperty("eax").GetInt64(), esi = 0x410000;
            bool cf = OriginalNameLookup.Find(m, ref eax, ref esi);
            byte[] output = [.. BitConverter.GetBytes(cf ? 1u : 0u), .. BitConverter.GetBytes(eax), .. BitConverter.GetBytes(esi)];
            digest.AppendData(output); if (!cf) found++;
            string hex = Convert.ToHexStringLower(SHA256.HashData(output))[..10];
            if (hex != c.GetProperty("sha256_prefix").GetString() && firstMismatch < 0) firstMismatch = count;
            count++;
        }
        GD.Print($"Name lookup: first mismatch {firstMismatch}; {found} found");
        var summary = root.GetProperty("results").GetProperty("lookup2");
        Check(count == summary.GetProperty("case_count").GetInt32() && found > 60 && found < count - 60, $"Name lookup reference coverage ({count} cases, {found} found)");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == summary.GetProperty("sha256").GetString(), "Name lookup in the pages of records LE:1 19799 matches original x86");
    }
}
