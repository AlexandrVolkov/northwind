namespace Northwind;

/// <summary>LE:1 D2D1 and 4409, using the map's three validated planes.
/// References passed to objectAt are offsets from DS:[6AA].</summary>
public static class OriginalOccupancyClaim
{
    public static uint Run(OriginalOccupancyMap map, byte[] actor, byte width, byte height,
        uint replacement, uint expected, ushort cx, Func<uint, byte[]> objectAt)
    {
        uint x = BitConverter.ToUInt32(actor, 4), y = BitConverter.ToUInt32(actor, 8);
        if ((byte)cx == 0)
            return map.ReplaceMatchingFootprint(width, height, actor[13], x, y, expected, replacement);

        var area = map.Locate(width, height, actor[13], x, y);
        byte flags = (byte)((cx >> 8) << 3);
        uint conflicts = 0;
        for (int row = 0; row < height; row++)
        for (int col = 0; col < width; col++)
        {
            int index = area.Start + row * map.Width + col;
            uint current = map.Cells[index];
            if (current == expected)
            {
                map.SetCell(index, replacement);
                continue;
            }
            if (current == 0 || current == replacement) continue;
            conflicts++; // Each occupied cell counts, even after the first hit on this object.
            var victim = objectAt(current);
            if ((sbyte)victim[0x19] <= 0) continue;
            victim[0x19] = 0;
            victim[0x17] = (byte)((victim[0x17] & 0xe7) | flags);
        }
        return conflicts;
    }
}
