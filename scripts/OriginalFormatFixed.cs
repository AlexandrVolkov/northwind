using System.Buffers.Binary;

namespace Northwind;

/// <summary>LE:1 D1E, f/F with flag 10h: the 16.16 branch at E55 followed by the field logic at 10CC.</summary>
public static class OriginalFormatFixed
{
    public readonly record struct Result(byte[] Text, uint ReturnOffset, uint ArgumentBytes);

    public static Result Format(Span<byte> descriptor, int argument)
    {
        if (descriptor.Length < 28 || descriptor[0x15] is not ((byte)'f' or (byte)'F') ||
            (descriptor[0x14] & 0x10) == 0)
            throw new ArgumentException("Expected an f/F fixed-point field");

        int precision = BinaryPrimitives.ReadInt32LittleEndian(descriptor[8..]);
        var (text, places) = OriginalFixedFormat.Format(argument, precision);
        bool negative = text[0] == '-';
        byte flags = descriptor[0x14];
        if (negative || (flags & 6) != 0)
        {
            descriptor[0x17] = negative ? (byte)'-' : (flags & 2) != 0 ? (byte)' ' : (byte)'+';
            descriptor[0x18] = 0;
        }
        if (descriptor[0x16] == '*')
        {
            descriptor[0x17] = 0;
            descriptor[0x14] &= 0xf9;
        }
        int prefix = descriptor[0x17..].IndexOf((byte)0);
        if (prefix < 0) throw new ArgumentException("Unterminated field prefix");
        int count = text.Length - (negative ? 2 : 1);
        int padding = Math.Max(0, places-count);
        int width = BinaryPrimitives.ReadInt32LittleEndian(descriptor[4..]);
        BinaryPrimitives.WriteInt32LittleEndian(descriptor[4..], unchecked(width-count-padding-prefix));
        BinaryPrimitives.WriteInt32LittleEndian(descriptor[8..], count);
        BinaryPrimitives.WriteInt32LittleEndian(descriptor[12..], padding);
        return new(text, negative ? 1u : 0u, 4);
    }
}
