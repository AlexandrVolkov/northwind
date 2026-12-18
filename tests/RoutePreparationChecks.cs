using System.Security.Cryptography;
using System.Text.Json;
using Northwind;
using static System.Buffers.Binary.BinaryPrimitives;

public partial class TestRunner
{
    private void RoutePreparationChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/route-preparation.json");
        var seed = new byte[65536];
        for (int i = 0; i < seed.Length; i++) seed[i] = (byte)(i * 37 + i / 256);
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var ds = new byte[seed.Length];
        for (int i = 0; i < fixture.RootElement.GetProperty("count").GetInt32(); i++)
        {
            seed.CopyTo(ds, 0);
            int army = i % 6;
            WriteUInt32LittleEndian(ds.AsSpan(0x6ce + 86 * army), (uint)(0x5000 + army * 0x1600));
            var r = ds.AsSpan(0x4000);
            r[0] = (byte)army;
            r[1] = r[2] = r[12] = 0;
            r[3] = (byte)(i / 4 % 16);
            WriteUInt32LittleEndian(r[4..], unchecked((uint)i * 0x100003f));
            WriteUInt32LittleEndian(r[8..], unchecked(uint.MaxValue - (uint)i * 0x2000021));
            r[13] = (byte)i;
            r[14] = (byte)(i / 6 % 32);
            OriginalRoutePreparation.Prepare(ds, 0x4000);
            hash.AppendData(ds);
        }
        Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == fixture.RootElement.GetProperty("sha256").GetString(),
            "73F5..7497 owner, layer, template, byte bounds and untouched DS match Unicorn");
    }
}
