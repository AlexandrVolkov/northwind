using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    /// <summary>Replays tests/fixtures/pixel-shuffles.json (tools/verify_pixel_shuffles.py): the register-only pixel shuffles of LE:1 (265 procedures made of MOV, ROR, XCHG, XOR, AND, CLC) give the same registers and the flags CF/ZF/SF as the x86 on 16 generated inputs each.</summary>
    private void PixelShuffleChecks()
    {
        using var reference = GameData.Read<JsonDocument>("res://tests/fixtures/pixel-shuffles.json");
        var root = reference.RootElement; int inputs = root.GetProperty("inputs").GetInt32(); int bad = 0, count = 0;
        using var total = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var addresses = root.GetProperty("addresses").EnumerateArray().Select(a => a.GetUInt32()).ToArray(); var per = root.GetProperty("per_function");
        foreach (uint address in addresses)
        {
            using var each = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            for (int k = 0; k < inputs; k++)
            {
                uint x = unchecked(address * 0x9E3779B1u + (uint)k * 0x85EBCA6Bu + 1u); if (x == 0) x = 1;
                var v = new uint[5];
                for (int i = 0; i < 5; i++) { x ^= x << 13; x ^= x >> 17; x ^= x << 5; v[i] = x; }
                var g = new ActionRegs { Eax = v[0], Ebx = v[1], Ecx = v[2], Edx = v[3], Cf = (v[4] & 1) != 0, Zf = ((v[4] >> 1) & 1) != 0, Sf = ((v[4] >> 2) & 1) != 0 };
                OriginalPixelShuffles.Run(address, g);
                var o = new byte[17]; BitConverter.GetBytes(g.Eax).CopyTo(o, 0); BitConverter.GetBytes(g.Ebx).CopyTo(o, 4); BitConverter.GetBytes(g.Ecx).CopyTo(o, 8); BitConverter.GetBytes(g.Edx).CopyTo(o, 12);
                o[16] = (byte)((g.Cf ? 1 : 0) | (g.Zf ? 2 : 0) | (g.Sf ? 4 : 0));
                each.AppendData(o); total.AppendData(o); count++;
            }
            if (Convert.ToHexStringLower(each.GetHashAndReset())[..10] != per.GetProperty($"{address:x}").GetString()) bad++;
        }
        Check(bad == 0 && addresses.Length == OriginalPixelShuffles.Addresses.Length && Convert.ToHexStringLower(total.GetHashAndReset()) == root.GetProperty("sha256").GetString(), $"The pixel shuffles of LE:1 match the original x86 ({addresses.Length} procedures, {count} inputs, {bad} different)");
    }
}
