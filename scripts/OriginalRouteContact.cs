namespace Northwind;

/// <summary>7FA7..811F. Probe returns BL and the destination's flat top-left plane index (ECX).
/// Search returns an unpacked direction stream with its terminator, or null on failure.</summary>
public static class OriginalRouteContact
{
    public static (byte Heading, byte Status) Next(OriginalRoutePool pool, OriginalOccupancyMap map,
        byte[] actor, byte width, byte height, uint reference, RouteCell goal, ref byte budget,
        Func<byte[]?> search, Func<byte, (byte Code, int Start)> probe, Func<uint, byte[]> objectAt)
    {
        uint x = BitConverter.ToUInt32(actor, 4), y = BitConverter.ToUInt32(actor, 8);
        byte layer = actor[13];
        void Occupy(uint value) => map.WriteFootprint(width, height, layer, x, y, value);
        while (true)
        {
            if (OriginalRoutePool.Cursor(actor) != OriginalRoutePool.NoRoute)
            {
                byte direction = pool.Peek(actor);
                if ((direction & 8) != 0)
                {
                    pool.Release(actor);
                    if ((x >> 5) == goal.X && (y >> 5) == goal.Y) return (goal.Y, 0);
                }
                else
                {
                    (byte code, int start) result;
                    Occupy(0);
                    try { result = probe(direction); }
                    finally { Occupy(reference); }
                    if (result.code == 0)
                    {
                        // 43B7 starts at the address returned by 7C63, after restoring the old footprint.
                        for (int row = 0; row < height; row++)
                        for (int col = 0; col < width; col++)
                            map.SetCell(result.start + row*map.Width + col, reference);
                        pool.Consume(actor);
                        return (direction, 0x20);
                    }
                    if (result.code == 3)
                        Contact(map, x, y, layer, width, height, direction, objectAt);
                    if (result.code != 255) return (direction, 2);
                }
            }
            pool.Release(actor);
            if (budget == 0) return Wait(actor);
            budget--;
            byte[]? path;
            Occupy(0);
            try { path = search(); }
            finally { Occupy(reference); }
            if (path == null) return ((byte)((map.Width-width)*4), 1);
            if (!pool.Allocate(actor, path)) return Wait(actor);
        }
    }

    // 809D and the separate release entry at 80A5.
    public static (byte Heading, byte Status) Wait(byte[] actor) => ((byte)(actor[0x25]&7), 2);
    public static byte Cancel(OriginalRoutePool pool, byte[] actor)
    {
        pool.Release(actor);
        return 1;
    }

    private static void Contact(OriginalOccupancyMap map, uint x, uint y, byte layer, byte width,
        byte height, byte direction, Func<uint, byte[]> objectAt)
    {
        // BB26 probes a full footprint dimension away, independently of the admission address.
        var delta = OriginalRouteSearch.Deltas[direction];
        byte cx = (byte)((x>>5) + width*delta.X), cy = (byte)((y>>5) + height*delta.Y);
        if (cx >= map.Width || cy >= map.Height) return;
        uint other = map.Cells[((layer&3)*map.Height + cy)*map.Width + cx];
        if (other == 0) return;
        var victim = objectAt(other);
        if ((sbyte)victim[25] <= 0) return;
        victim[25] = 0;
        victim[23] = (byte)((victim[23]&0xe0)|0x11);
    }
}
