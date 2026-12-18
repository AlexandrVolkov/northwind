using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void ObjectCycleChecks()
    {
        var hashes = GameData.Read<string[]>("res://tests/fixtures/object-cycle.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        static void Put(byte[] data, int offset, int value) => BitConverter.TryWriteBytes(data.AsSpan(offset), value);
        static OriginalObjectCycle.Template Resolve(byte army, byte kind) => new(
            (uint)(0x50000+1024*army+171*kind), (uint)(0x60000+1024*army+32*kind), (byte)(kind+1), (byte)(army+1));
        int index = 0;
        foreach (int count in new[] { 1, 4, 16 })
        {
            for (int i = 0; i < 128; i++)
            {
                var cycle = new OriginalObjectCycle
                {
                    Countdown = new byte[] { 1, 1, 1, 1, 2, 0 }[i%6],
                    Tick = (byte)(i*7), FsTick = (byte)(255-i)
                };
                var participants = new byte[count][];
                var pool = new byte[512*count];
                for (int owner = 0; owner < count; owner++)
                {
                    var p = participants[owner] = new byte[245];
                    int start = 512*owner+64;
                    Put(p, 14, start);
                    Put(p, 9, start+64*((i+owner)%5));
                    for (int j = 0; j < 5; j++)
                    {
                        int pos = start+j*64;
                        pool[pos] = (byte)((owner+j)%3);
                        pool[pos+14] = (byte)((i+j)%4);
                        pool[pos+23] = 255;
                        pool[pos+24] = (byte)((i+j)%4);
                        pool[pos+25] = (byte)(i*3+j);
                        Put(pool, pos+16, 64);
                        Put(pool, pos+28, i%3 != 0 ? start+(j+1)%5*64 : 0);
                    }
                }
                void Dispatch(OriginalObjectCycle.Update update)
                {
                    int pos = (int)update.Offset;
                    var t = update.Template;
                    digest.AppendData(BitConverter.GetBytes(pos));
                    digest.AppendData(BitConverter.GetBytes(t.Script));
                    digest.AppendData(BitConverter.GetBytes(t.Address));
                    digest.AppendData(new byte[] { update.Ah, t.Width, t.Height });
                    pool[pos+25] = (byte)(i+pos/64);
                    if (pos%512 != 64) return;
                    var owner = update.Owner;
                    if (i%4 == 1) Put(participants[owner], 9, owner*512+384);
                    if (i%4 == 2) { Put(participants[owner], 9, pos); Put(pool, pos+16, 0); }
                    if (i%4 == 3) Put(pool, pos+16, 128);
                }
                if (i%5 == 0) cycle.Traverse(participants, pool, Resolve, Dispatch);
                else cycle.Step(i%7 != 0, participants, pool, Resolve, Dispatch);
                digest.AppendData(new byte[] { cycle.Countdown, cycle.Tick, cycle.FsTick });
                digest.AppendData(pool);
                foreach (var p in participants) digest.AppendData(p.AsSpan(9, 4));
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[index++],
                $"42BB/42E7 callback order and mutation of {count} owner chains");
        }
    }
}
