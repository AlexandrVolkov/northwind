using System.Buffers.Binary;

namespace Northwind;

/// <summary>LE:1 B94/BB8 bounded zero-terminated scans.</summary>
public static class OriginalStringBounds
{
    public static uint Length8(ReadOnlySpan<byte> source, uint limit)
    {
        uint count = 0;
        while (count < source.Length)
        {
            if (source[(int)count] == 0 || count == limit) return count;
            count++;
        }
        throw new ArgumentException("Source has no terminator within the supplied span");
    }

    public static uint Length16(ReadOnlySpan<byte> source, uint limit)
    {
        uint count = 0;
        while ((ulong)(count + 1) * 2 <= (ulong)source.Length)
        {
            if (BinaryPrimitives.ReadUInt16LittleEndian(source[(int)(count * 2)..]) == 0 || count == limit) return count;
            count++;
        }
        throw new ArgumentException("Source has no 16-bit terminator within the supplied span");
    }
}
