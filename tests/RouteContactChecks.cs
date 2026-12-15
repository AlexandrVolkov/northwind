using System.Runtime.InteropServices;
using System.Security.Cryptography;
using Northwind;

public partial class TestRunner
{
    private void RouteContactChecks()
    {
        RouteCycleFrameChecks();
        var hashes = GameData.Read<string[]>("res://tests/fixtures/route-contact.json");
        using var digest = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        for (int mode = 0; mode < 16; mode++)
        {
            for (int i = 0; i < 128; i++)
            {
                byte layer = (byte)(i%3), owner = (byte)(i%2);
                byte width = (byte)(1+i/8%2), height = (byte)(1+i/16%2);
                byte budget = (byte)(mode == 4 ? 0 : 1+i%3);
                var goal = new RouteCell((byte)(mode == 8 ? 4 : 6), 4);
                var map = new OriginalOccupancyMap(8, 8);
                if (mode != 12) for (int j = 0; j < 192; j++) map.SetCell(j, 512);
                map.WriteFootprint(width, height, layer, 128, 128, 256);
                byte[] actor = new byte[64], victim = new byte[64];
                victim[23] = (byte)(i*13);
                victim[25] = new byte[] { 0, 1, 127, 128 }[i/8%4];
                actor[3] = owner; actor[4] = actor[8] = 128; actor[13] = layer; actor[37] = (byte)i;
                var pool = new OriginalRoutePool(2);
                if (mode == 9) Array.Clear(pool.Storage);
                uint cursor = (uint)(owner*16384+i/32%2);
                if (mode is 4 or 5 or 9 or 10 or 13) cursor = uint.MaxValue;
                else pool.Storage[owner*8192] = (byte)((mode is 8 or 14 ? 8 : i%8) << (int)(4*(cursor&1)));
                OriginalRoutePool.SetCursor(actor, cursor);
                byte[]? Search()
                {
                    digest.AppendData(MemoryMarshal.AsBytes(map.Cells));
                    digest.AppendData("S"u8);
                    if (mode == 5) return null;
                    return mode == 10 ? [8, 0] : [(byte)((i+1)%8), 4, 8, 0];
                }
                int probes = 0;
                (byte, int) Probe(byte direction)
                {
                    digest.AppendData(MemoryMarshal.AsBytes(map.Cells));
                    digest.AppendData(new byte[] { direction });
                    byte code = mode switch
                    {
                        1 => 1, 2 => 2, 3 or 12 => 3, 6 => 255, 7 when probes == 0 => 255, 11 => 7, _ => 0
                    };
                    probes++;
                    return (code, layer*64+18);
                }
                (byte direction, byte status) = mode == 15
                    ? ((byte)0, OriginalRouteContact.Cancel(pool, actor))
                    : OriginalRouteContact.Next(pool, map, actor, width, height, 256, goal, ref budget,
                        Search, Probe, offset => offset == 512 ? victim : throw new InvalidOperationException());
                digest.AppendData(actor);
                digest.AppendData(victim);
                digest.AppendData(MemoryMarshal.AsBytes(map.Cells));
                digest.AppendData(pool.Bytes);
                digest.AppendData(new byte[] { budget, status, direction });
            }
            Check(Convert.ToHexStringLower(digest.GetHashAndReset()) == hashes[mode], $"7FA7/809D contact case {mode}");
        }
    }
}
