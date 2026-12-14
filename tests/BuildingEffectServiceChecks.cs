using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;
using static Northwind.OriginalBuildingEffectServices;

public partial class TestRunner
{
    private void BuildingEffectServiceChecks()
    {
        using var doc = GameData.Read<JsonDocument>("res://tests/fixtures/building-effect-services.json");
        var sums = new Dictionary<string, List<byte>>
            { ["sound"] = [], ["flight"] = [], ["strike"] = [], ["template"] = [] };
        for (int i = 0; i < 256; i++)
        {
            byte army = (byte)(1+i%2);
            var r = new byte[34];
            r[1] = army;
            WriteUInt32LittleEndian(r.AsSpan(7), (uint)i);
            WriteUInt32LittleEndian(r.AsSpan(12), (uint)(255-i));
            Sound(r, (uint)(7+i%2), a => 0x70000u+a, (ax, bx, cx, dx, si) =>
            {
                foreach (uint v in new[] { ax, bx, cx, dx, si }) sums["sound"].AddRange(BitConverter.GetBytes(v));
            });
            var g = new BuildingRegs { Eax = new uint[] { 1, 4, 5 }[i%3], Ebx = (uint)(2+i%3) };
            byte[] victim = new byte[50], dat = new byte[171];
            byte Hit(ushort ax) => Strike(r, ax, 8, new uint[64], [(byte)i],
                (plane, cell) => plane == i%4 && cell == 17 && i%5 != 0 ? 0x1000u : 0,
                reference => reference == 0x1000 ? (victim, dat) : null);
            void Run(int slot) => Service(slot, r, g, 256, 256, () => (byte)i, () => (byte)(i*73), Hit);
            Run(0xad);
            sums["flight"].AddRange(r);
            for (int j = 0; j < 4; j++)
            {
                Run(0xa5);
                sums["flight"].AddRange(r);
                sums["flight"].Add(g.Zf ? (byte)1 : (byte)0);
            }
            WriteUInt32LittleEndian(r.AsSpan(7), 48);
            WriteUInt32LittleEndian(r.AsSpan(12), 80);
            r[5] = (byte)i;
            victim[4] = (byte)(48+i%20); victim[8] = 80; victim[0x19] = (byte)(i%13);
            dat[3] = dat[4] = 1; dat[0x41] = (byte)(i%7 == 0 ? 128 : 0); dat[0x44] = (byte)(i/3%8);
            g.Eax = new uint[] { 2, 5, 6 }[i%3];
            Run(0xa9);
            sums["strike"].AddRange(victim);
            sums["strike"].Add((byte)g.Eax);
            r[0] = army; r[14] = (byte)(i%22);
            sums["template"].AddRange(BitConverter.GetBytes(TemplateAddress(r, a => 0x40000u+a*0x1000u)));
        }
        foreach (var (key, bytes) in sums)
            Check(Convert.ToHexStringLower(SHA256.HashData(bytes.ToArray())) == doc.RootElement.GetProperty(key).GetString(),
                $"Building effect service {key}");
    }
}
