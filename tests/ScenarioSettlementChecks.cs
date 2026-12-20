using System.Buffers.Binary;
using System.Security.Cryptography;
using System.Text.Json;
using Northwind;

public partial class TestRunner
{
    private void ScenarioSettlementChecks()
    {
        using var fixture = GameData.Read<JsonDocument>("res://tests/fixtures/scenario-settlements.json");
        var expected = fixture.RootElement;
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        var ds = new byte[0x600000];
        Array.Fill(ds, (byte)0xa5);
        var meta = new byte[9];
        int cases = 0, requests = 0, failures = 0;
        for (int count = 0; count < 256; count++)
        foreach (bool fail in new[] { false, true })
        foreach (bool moved in new[] { false, true })
        {
            for (int i = 0; i < 0x4000; i++) ds[i] = (byte)(i * 37 + 11);
            ds[0x6c6] = (byte)count;
            var world = new SettlementAllocation(fail, moved);
            var result = OriginalScenarioSettlements.Load(ds, world);
            digest.AppendData(ds.AsSpan(0, 0x4000));
            BinaryPrimitives.WriteUInt32LittleEndian(meta, result.Error);
            meta[4] = result.Carry ? (byte)1 : (byte)0;
            BinaryPrimitives.WriteUInt32LittleEndian(meta.AsSpan(5), world.Requested);
            digest.AppendData(meta);
            cases++; requests += world.Calls; if (result.Carry) failures++;
        }
        Check(cases == expected.GetProperty("cases").GetInt32(), "1E4F0 all participant counts");
        Check(requests == expected.GetProperty("requests").GetInt32(), "1E4F0 zero skips allocation");
        Check(failures == expected.GetProperty("failures").GetInt32(), "1E4F0 allocation failures");
        Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == expected.GetProperty("sha256").GetString(), "1E4F0 complete globals and result");
        Check(ds.AsSpan(0x400000).IndexOfAnyExcept((byte)0xa5) < 0, "1E4F0 does not initialize allocated bytes");
    }

    private sealed class SettlementAllocation(bool fail, bool moved) : IScenarioObjectWorld
    {
        public uint Requested;
        public int Calls;
        public byte[]? ReadFile(string name) => throw new InvalidOperationException("1E4F0 opens no files");
        public ScenarioAllocation? Allocate(uint bytes)
        {
            Calls++; Requested = bytes;
            return fail ? null : new(moved ? 0x420000u : 0x400000u, moved ? 0xfedcba98u : 0x76543210u);
        }
    }
}
