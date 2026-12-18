using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void PopulationPoolChecks()
    {
        var hashes = GameData.Read<string[]>("res://tests/fixtures/population-pool.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        static void Put(byte[] b, int p, int value) => BitConverter.TryWriteBytes(b.AsSpan(p), value);
        static byte[] Template(byte army, byte kind)
        {
            var t = new byte[171];
            Put(t, 0x40, new[] { 8, 0x108, 0x28, 0 }[kind]);
            t[0x46] = army;
            Put(t, 0x78, 32+army*33);
            Put(t, 0x88, kind+army);
            return t;
        }
        int index = 0;
        foreach (int count in new[] { 2, 7, 16 })
        {
            for (int i = 0; i < 128; i++)
            {
                var pool = new byte[1024*count];
                var owners = new byte[count][];
                for (int owner = 0; owner < count; owner++)
                {
                    var p = owners[owner] = new byte[245];
                    Array.Fill(p, (byte)(owner+i));
                    int pos = owner*1024+32;
                    Put(p, 14, pos);
                    Put(p, 0x24, i%4);
                    for (int j = 0; j < (owner+i)%10; j++)
                    {
                        int step = 48+j%3*13;
                        pool[pos] = (byte)((owner+j)%2);
                        pool[pos+14] = (byte)((j+i)%4);
                        pool[pos+25] = new byte[] { 0, 1, 2, 127, 128 }[(i+owner+j)%5];
                        Put(pool, pos+4, (i+j*17)%72*32);
                        Put(pool, pos+8, (owner+j*13)%56*32);
                        Put(pool, pos+16, step);
                        pos += step;
                    }
                    Put(p, 9, pos);
                }
                var box = OriginalPopulationPool.Recount(owners, pool, Template, 72, 56);
                void Snapshot()
                {
                    foreach (var p in owners) digest.AppendData(p);
                    foreach (uint value in new[] { box.MaxX, box.MaxY, box.MinX, box.MinY })
                        digest.AppendData(BitConverter.GetBytes(value));
                }
                Snapshot();
                OriginalParticipantStats.Grow(owners, (uint)(i%8*128));
                Snapshot();
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[index++],
                $"D453 and D40C match 128 pools of {count} participants");
        }
    }
}
