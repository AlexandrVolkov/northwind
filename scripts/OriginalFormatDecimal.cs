using System.Buffers.Binary;

namespace Northwind;

/// <summary>LE:1 D1E integer d/i/u/x/X branches, including descriptor bookkeeping.</summary>
public static class OriginalFormatDecimal
{
    public readonly record struct Result(byte[] Text, uint ReturnOffset);

    public static Result Format(Span<byte> descriptor, uint argument)
    {
        if (descriptor.Length < 28 || descriptor[0x15] is not ((byte)'d' or (byte)'i' or (byte)'u' or (byte)'x' or (byte)'X'))
            throw new ArgumentException("Expected a d/i/u/x/X format descriptor");
        byte specifier = descriptor[0x15];
        bool hex = specifier is (byte)'x' or (byte)'X';
        bool unsigned = specifier == (byte)'u' || hex;
        byte flags = descriptor[0x14];
        if ((flags & 0x20) == 0 && (flags & 0x10) != 0)
            argument = unsigned ? (ushort)argument : unchecked((uint)(short)argument);
        if (unsigned) flags &= 0xf9;
        uint requested = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[8..]);
        byte[] text = unsigned ? OriginalRadixFormat.Format(argument, hex ? 16 : 10) : OriginalRadixFormat.FormatSigned(argument, 10);
        if (specifier == (byte)'X') OriginalAsciiCase.Uppercase(text);
        if (requested == 0 && text[0] == (byte)'0' && text[1] == 0)
            text = [0];
        bool negative = text[0] == (byte)'-';
        uint digitCount = (uint)(text.Length - 1 - (negative ? 1 : 0));
        uint padding = requested != uint.MaxValue && requested > digitCount ? requested - digitCount : 0;
        byte prefix = hex ? (flags & 1) != 0 && argument != 0 ? (byte)'0' : (byte)0
            : negative ? (byte)'-' : (flags & 2) != 0 ? (byte)' ' : (flags & 4) != 0 ? (byte)'+' : (byte)0;
        byte prefixSecond = hex && prefix != 0 ? specifier : (byte)0;
        if (requested != uint.MaxValue) descriptor[0x16] = (byte)' ';
        if (descriptor[0x16] == (byte)'*')
        {
            prefix = 0;
            flags &= 0xf9;
        }
        uint width = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[4..]);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[4..], unchecked(width - digitCount - padding - (prefix != 0 ? (hex ? 2u : 1u) : 0u)));
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[8..], digitCount);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[0x0c..], padding);
        descriptor[0x14] = flags;
        descriptor[0x17] = prefix;
        descriptor[0x18] = prefixSecond;
        return new Result(text, negative ? 1u : 0u);
    }
}
