using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void PoolAllocatorChecks()
    {
        PoolCycleFrameChecks();
        var hashes = GameData.Read<string[]>("res://tests/fixtures/pool-allocator.json");
        int index = 0;
        foreach (int gap in new[] { 0, 64 })
        foreach (byte size in new byte[] { 63, 64, 65 })
        {
            var m = new AllocMemory { PoolBase = 0x40000 };
            var dat = new byte[2+2*171];
            BitConverter.TryWriteBytes(dat.AsSpan(), (ushort)342);
            dat[2] = 64;
            int row = 2+171;
            dat[row] = size;
            dat[row+0x3b] = 0x30;
            dat[row+0x45] = 0x45;
            BitConverter.TryWriteBytes(dat.AsSpan(row+0x48), (ushort)0x1234);
            OriginalPoolAllocator.LoadArmy(m, 0, dat, 0x60000);
            m.First[0] = m.PoolBase;
            m.End[0] = 1023*64;
            for (uint j = 0; j < 1023; j++) m.Put(m.PoolBase+j*64+16, j == 1 ? (uint)(64+gap) : 64);
            int calls = 0;
            var (ok, offset) = OriginalPoolAllocator.Allocate(m, 0, 0, 1, 2, 333, 444, 0, [11, 12, 13],
                (a, b, c, d, p) =>
                {
                    calls++;
                    Check(a == 0x34 && b == 11 && c == 12 && d == 13 && m.ScriptAddress == 0x60030,
                        "A758 calls the DAT script with AH=0 and stack arguments");
                });
            Check(calls == (ok ? 1 : 0) && offset == (gap >= size ? 128u : 1023u*64), "A758 first fitting record");
            using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
            digest.AppendData(m.Pool.AsSpan(0, 65536));
            digest.AppendData(BitConverter.GetBytes(m.End[0]));
            digest.AppendData(new byte[] { ok ? (byte)0 : (byte)1 });
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[index++],
                $"A758 gap {gap}, size {size} matches Unicorn");
        }
    }
}
