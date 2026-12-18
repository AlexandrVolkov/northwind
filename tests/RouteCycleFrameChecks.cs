using System.Runtime.InteropServices;
using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void RouteCycleFrameChecks()
    {
        var traces = GameData.Read<string[]>("res://tests/fixtures/route-cycle-frames.json");
        var routes = new OriginalRoutePool(2);
        var map = new OriginalOccupancyMap(8, 8);
        var cycle = new OriginalObjectCycle();
        var pool = new byte[384];
        byte[][] participants = [new byte[245], new byte[245]];
        for (int i = 0; i < 2; i++)
        {
            int offset = 256 + i*64, x = i == 0 ? 2 : 5;
            BitConverter.TryWriteBytes(participants[i].AsSpan(9), offset+64);
            BitConverter.TryWriteBytes(participants[i].AsSpan(14), offset);
            var r = pool.AsSpan(offset, 64);
            r[3] = (byte)i; r[4] = (byte)(x*32); r[8] = 128; r[16] = 64; r[25] = 40;
            r.Slice(40, 4).Fill(255);
            map.SetCell(32+x, (uint)offset);
        }
        using var hash = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        for (int tick = 0; tick < traces.Length; tick++)
        {
            byte budget = 2;
            var moves = new List<(int Offset, int Old, int Delta)>();
            cycle.Step(true, participants, pool, (_, _) => new(0x50000, 0x60000, 1, 1), update =>
            {
                int offset = (int)update.Offset, other = offset == 256 ? 320 : 256;
                var actor = pool[offset..(offset+64)];
                var victim = pool[other..(other+64)];
                int old = 32 + (actor[4] >> 5);
                byte inward = (byte)(offset == 256 ? 2 : 6);
                byte[] Search() => [inward, tick >= 300 ? inward : (byte)(8-inward), 8, 0];
                (byte, int) Probe(byte direction)
                {
                    int cell = old + (direction == 2 ? 1 : -1);
                    return ((byte)(map.Cells[cell] == 0 ? 0 : 3), cell);
                }
                var (direction, status) = OriginalRouteContact.Next(routes, map, actor, 1, 1,
                    update.Offset, new RouteCell(7, 7), ref budget, Search, Probe,
                    p => p == other ? victim : throw new InvalidOperationException());
                actor.CopyTo(pool, offset);
                victim.CopyTo(pool, other);
                hash.AppendData(new byte[] { direction, status });
                hash.AppendData(MemoryMarshal.AsBytes(map.Cells));
                if (status == 32) moves.Add((offset, old, direction == 2 ? 1 : -1));
            });
            foreach (var move in moves)
            {
                map.SetCell(move.Old, 0);
                pool[move.Offset+4] = (byte)((move.Old-32+move.Delta)*32);
            }
            hash.AppendData(pool.AsSpan(256));
            hash.AppendData(MemoryMarshal.AsBytes(map.Cells));
            hash.AppendData(routes.Bytes);
            hash.AppendData(new byte[] { cycle.Countdown, cycle.Tick, cycle.FsTick, budget });
            Check(Convert.ToHexStringLower(hash.GetHashAndReset()) == traces[tick], $"Route contact frame {tick}");
        }
        Check(pool[281] == 0 && pool[345] == 0, "Mutual contact after 304 ticks");
    }
}
