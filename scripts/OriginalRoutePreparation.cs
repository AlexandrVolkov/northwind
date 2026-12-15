using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 73F5..7497 including 6877. Pointers are offsets in the supplied DS image.</summary>
public static class OriginalRoutePreparation
{
    public static void Prepare(Span<byte> ds, int unit)
    {
        var r = ds[unit..];
        int owner = 0x97a + 0xf5 * r[3];
        int army = 0x6ca + 0x56 * r[0];
        uint address = ReadUInt32LittleEndian(ds[(army + 4)..]) + 171u * r[14];
        var template = ds[checked((int)address)..];
        ds.Slice(owner + 0x12, 4).CopyTo(ds[0x2798..]);
        WriteUInt32LittleEndian(ds[0x1c49..], address);
        ds[0x2741] = template[0x3f];
        int layer = ds[0x2750] = (byte)(r[13] & 3);
        ds.Slice(0x18ce + 4 * layer, 4).CopyTo(ds[0x2794..]);
        byte width = ds[0x273f] = template[3];
        byte height = ds[0x2740] = template[4];
        unchecked
        {
            ds[0x2748] = (byte)(ds[0x18e2] - height);
            ds[0x2749] = (byte)(ds[0x18de] - width);
            int y = ds[0x274f] = (byte)((ReadUInt32LittleEndian(r[8..]) >> 5) - height / 2);
            int x = ds[0x274e] = (byte)((ReadUInt32LittleEndian(r[4..]) >> 5) - width / 2);
            ds[0x274d] = (byte)(y + 16);
            ds[0x274c] = (byte)(y - 16);
            ds[0x274b] = (byte)(x + 16);
            ds[0x274a] = (byte)(x - 16);
        }
    }
}
