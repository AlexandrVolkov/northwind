using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>The interactive INT 33h branch of 114E8 and the defeat wait loop at 19CD5.</summary>
public static class OriginalDefeatInput
{
    public static void Begin(Span<byte> ds)
    {
        ds.Slice(0x1c35, 2).Clear();
        ds.Slice(0x193a, 4).Clear();
    }

    // Pass the actual EBX returned by function 3, normally the zero-extended button mask.
    public static void Poll(Span<byte> ds, uint ebx, ushort x, ushort y)
    {
        ushort previous = ReadUInt16LittleEndian(ds[0x193a..]);
        bool changed = (ushort)ebx != previous;
        if (changed) WriteUInt32LittleEndian(ds[0x193a..], ebx);
        ds[0x194b] = changed ? (byte)previous : (byte)0;
        WriteUInt32LittleEndian(ds[0x1932..], x);
        WriteUInt32LittleEndian(ds[0x1936..], y);
        WriteUInt32LittleEndian(ds[0x194d..], x);
        WriteUInt32LittleEndian(ds[0x1951..], y);

        static uint World(int mouse, uint origin, uint limit)
        {
            uint value = unchecked(origin+(uint)Math.Max(0, mouse-16));
            return value < limit ? value : unchecked(limit-1);
        }
        WriteUInt32LittleEndian(ds[0x1955..], World(x, ReadUInt32LittleEndian(ds[0x190e..]), ReadUInt32LittleEndian(ds[0x18e6..])));
        WriteUInt32LittleEndian(ds[0x1959..], World(y, ReadUInt32LittleEndian(ds[0x1912..]), ReadUInt32LittleEndian(ds[0x18ea..])));
        WriteInt32LittleEndian(ds[0x195d..], Math.Clamp(x-ReadUInt16LittleEndian(ds[0x1965..]), 0, 608));
        WriteInt32LittleEndian(ds[0x1961..], Math.Clamp(y-ReadUInt16LittleEndian(ds[0x1967..]), 0, 448));
    }

    // After 3DB5 and 114E8, 19CFC tests the entire dword, with no button mask.
    public static bool Dismissed(ReadOnlySpan<byte> ds) =>
        ReadUInt16LittleEndian(ds[0x1c35..]) != 0 || ReadUInt32LittleEndian(ds[0x193a..]) != 0;
}
