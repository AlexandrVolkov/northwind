namespace Northwind;

/// <summary>C4CD..C5D6. Returns the pool offset of the visitor or zero.</summary>
public static class OriginalWaitingVisitor
{
    public static uint Find(OriginalOccupancyMap map, byte[] building, byte[] template, Func<uint, byte[]> objectAt)
    {
        int plane = building[13] & 3;
        if (plane == 3) throw new ArgumentOutOfRangeException(nameof(building));
        uint px = BitConverter.ToUInt32(building, 4), py = BitConverter.ToUInt32(building, 8);
        uint Probe(byte x, byte y)
        {
            if (x >= map.Width || y >= map.Height) return 0;
            return map.Cells[(plane * map.Height + y) * map.Width + x];
        }

        // C4FC tests EDI directly. Unlike the perimeter this accepts an occupant without bit 40h.
        if ((template[0x40]&8) != 0 && (template[0x53] | template[0x54]) != 0)
        {
            uint occupant = Probe((byte)((px+(sbyte)template[0x53]) >> 5), (byte)((py+(sbyte)template[0x54]) >> 5));
            if (occupant != 0) _ = objectAt(occupant);
            return occupant;
        }

        int wide = template[3]+1, high = template[4]+1;
        byte x = (byte)((px>>5) - ((wide+1)>>1)), y = (byte)((py>>5) - ((high+1)>>1));
        for (int side = 0; side < 4; side++)
        {
            int steps = side%2 == 0 ? wide : high;
            for (int j = 0; j < steps; j++)
            {
                switch (side)
                {
                    case 0: x++; break;
                    case 1: y++; break;
                    case 2: x--; break;
                    default: y--; break;
                }
                uint offset = Probe(x, y);
                if (offset != 0 && (objectAt(offset)[0x17]&0x40) != 0) return offset;
            }
        }
        return 0;
    }
}
