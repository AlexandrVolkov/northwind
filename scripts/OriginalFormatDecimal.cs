using System.Buffers.Binary;

namespace Northwind;

/// <summary>LE:1 D1E decimal d/i/u branches, including descriptor bookkeeping.</summary>
public static class OriginalFormatDecimal
{
    public readonly record struct Result(byte[] Text, uint ReturnOffset);

    public static Result Format(Span<byte> descriptor, uint argument)
    {
        if (descriptor.Length < 28 || descriptor[0x15] is not ((byte)'d' or (byte)'i' or (byte)'u'))
            throw new ArgumentException("Expected a d/i/u format descriptor");
        bool unsigned = descriptor[0x15] == (byte)'u';
        byte flags = descriptor[0x14];
        if ((flags & 0x20) == 0 && (flags & 0x10) != 0)
            argument = unsigned ? (ushort)argument : unchecked((uint)(short)argument);
        if (unsigned) flags &= 0xf9;
        uint requested = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[8..]);
        byte[] text = unsigned ? OriginalRadixFormat.Format(argument, 10) : OriginalRadixFormat.FormatSigned(argument, 10);
        if (requested == 0 && text[0] == (byte)'0' && text[1] == 0)
            text = [0];
        bool negative = text[0] == (byte)'-';
        uint digitCount = (uint)(text.Length - 1 - (negative ? 1 : 0));
        uint padding = requested != uint.MaxValue && requested > digitCount ? requested - digitCount : 0;
        byte prefix = negative ? (byte)'-' : (flags & 2) != 0 ? (byte)' ' : (flags & 4) != 0 ? (byte)'+' : (byte)0;
        if (requested != uint.MaxValue) descriptor[0x16] = (byte)' ';
        if (descriptor[0x16] == (byte)'*')
        {
            prefix = 0;
            flags &= 0xf9;
        }
        uint width = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[4..]);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[4..], unchecked(width - digitCount - padding - (prefix != 0 ? 1u : 0u)));
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[8..], digitCount);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[0x0c..], padding);
        descriptor[0x14] = flags;
        descriptor[0x17] = prefix;
        descriptor[0x18] = 0;
        return new Result(text, negative ? 1u : 0u);
    }
}
