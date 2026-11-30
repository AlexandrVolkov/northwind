using System.Buffers.Binary;

namespace Northwind;

/// <summary>LE:1 D1E string and string-character branches (s/S).</summary>
public static class OriginalFormatString
{
    public readonly record struct Result(uint ReturnPointer, uint ArgumentCursor);

    public static Result Format(
        Span<byte> descriptor,
        ReadOnlySpan<byte> source, uint sourceAddress,
        ReadOnlySpan<byte> fallback, uint fallbackAddress,
        bool nullPointer, uint argumentCursor)
    {
        if (descriptor.Length < 28 || descriptor[0x15] is not ((byte)'s' or (byte)'S'))
            throw new ArgumentException("Expected an s/S format descriptor");
        bool wide = (descriptor[0x14] & 0x20) != 0;
        ReadOnlySpan<byte> selected = nullPointer ? fallback : source;
        uint pointer = nullPointer ? fallbackAddress : sourceAddress;
        uint precision = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[8..]);
        uint value;
        if (descriptor[0x15] == (byte)'s')
            value = wide ? OriginalStringBounds.Length16(selected, precision) : OriginalStringBounds.Length8(selected, precision);
        else
        {
            if (selected.Length < (wide ? 2 : 1)) throw new ArgumentException("Missing string character");
            value = wide ? BinaryPrimitives.ReadUInt16LittleEndian(selected) : selected[0];
            pointer = unchecked(pointer + (wide ? 2u : 1u));
        }
        uint actual = precision == uint.MaxValue || value < precision ? value : precision;
        uint width = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[4..]);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[4..], unchecked(width - actual));
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[8..], actual);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[0x0c..], 0);
        descriptor[0x14] &= 0xf9;
        if (descriptor[0x16] == (byte)'*') descriptor[0x17] = 0;
        return new Result(pointer, unchecked(argumentCursor + ((descriptor[0x14] & 0x80) != 0 ? 8u : 4u)));
    }
}
