using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void PoolCycleFrameChecks()
    {
        var frames = GameData.Read<string[]>("res://tests/fixtures/pool-cycle-frames.json");
        var m = new AllocMemory { PoolBase = 0x40000, First = [0x40000, 0x50000],
            End = [0, 65536], Hint = [0, 65536] };
        var stats = new byte[2*0x1a35];
        var dat = new byte[2+171*4];
        static void Write(byte[] data, int pos, uint value) => BitConverter.TryWriteBytes(data.AsSpan(pos), value);
        BitConverter.TryWriteBytes(dat.AsSpan(), (ushort)684);
        for (int k = 0; k < 4; k++)
        {
            int p = 2 + 171*k;
            dat[p] = (byte)(48+8*k);
            dat[p+0x3b] = 0x30;
            Write(dat, p+0x40, new uint[] { 8, 0x108, 0x28, 0 }[k]);
            dat[p+0x45] = 69;
            dat[p+0x78] = 32;
            dat[p+0x88] = (byte)k;
        }
        OriginalPoolAllocator.LoadArmy(m, 0, dat, 0x60000);
        byte[][] owners = [new byte[245], new byte[245]];
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        for (int tick = 0; tick < frames.Length; tick++)
        {
            byte owner = (byte)(tick%2);
            int phase = tick/2%12;
            if (phase is 0 or 1 or 2 or 3 or 5 or 7)
            {
                var (ok, _) = OriginalPoolAllocator.Allocate(m, 0, owner, (byte)((tick/2+owner+tick/24)%4),
                    1, (uint)(64+tick*3), (uint)(96+tick*2), 0, [11,12,13], (_,_,_,_,_) => {});
                Check(ok, $"Allocation at tick {tick}");
            }
            else
            {
                var chain = new List<uint>();
                for (uint pos = m.Hint[owner]; pos < m.End[owner];)
                {
                    chain.Add(pos);
                    uint stride = m.U32(m.PoolBase + pos + 16);
                    if (stride == 0) throw new InvalidDataException();
                    pos += stride;
                }
                uint victim = phase switch { 4 or 9 => chain[1], 6 or 11 => chain[0], _ => chain[^1] };
                OriginalPoolRelease.Remove(m, victim, stats);
            }
            hash.AppendData(m.Pool);
            for (int i = 0; i < 2; i++)
            {
                hash.AppendData(stats.AsSpan(0x19f5+i*0x1a35, 8));
                Write(owners[i], 5, m.First[i]);
                Write(owners[i], 9, m.End[i]);
                Write(owners[i], 14, m.Hint[i]);
            }
            var box = OriginalPopulationPool.Recount(owners, m.Pool, (_, k) => dat.AsSpan(2+171*k, 171).ToArray(), 72, 56);
            void Snapshot()
            {
                foreach (var p in owners) hash.AppendData(p);
                foreach (uint v in new[] { box.MaxX, box.MaxY, box.MinX, box.MinY })
                    hash.AppendData(BitConverter.GetBytes(v));
            }
            Snapshot();
            OriginalParticipantStats.Grow(owners, (uint)tick*128);
            Snapshot();
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == frames[tick], $"Allocator and census frame {tick}");
        }
    }
}
