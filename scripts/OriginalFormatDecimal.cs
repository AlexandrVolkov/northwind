using System.Buffers.Binary;

namespace Northwind;

/// <summary>LE:1 D1E integer d/i/u/o/x/X branches, including descriptor bookkeeping.</summary>
public static class OriginalFormatDecimal
{
    public readonly record struct Result(byte[] Text, uint ReturnOffset);

    public static Result Format(Span<byte> descriptor, uint argument)
    {
        if (descriptor.Length < 28 || descriptor[0x15] is not ((byte)'d' or (byte)'i' or (byte)'u' or (byte)'o' or (byte)'x' or (byte)'X'))
            throw new ArgumentException("Expected a d/i/u/o/x/X format descriptor");
        byte specifier = descriptor[0x15];
        bool hex = specifier is (byte)'x' or (byte)'X';
        bool octal = specifier == (byte)'o';
        bool unsigned = specifier == (byte)'u' || octal || hex;
        byte flags = descriptor[0x14];
        if ((flags & 0x20) == 0 && (flags & 0x10) != 0)
            argument = unsigned ? (ushort)argument : unchecked((uint)(short)argument);
        if (unsigned) flags &= 0xf9;
        uint requested = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[8..]);
        byte[] text = unsigned ? OriginalRadixFormat.Format(argument, hex ? 16 : octal ? 8 : 10) : OriginalRadixFormat.FormatSigned(argument, 10);
        if (specifier == (byte)'X') OriginalAsciiCase.Uppercase(text);
        bool zeroSuppressed = requested == 0 && text[0] == (byte)'0' && text[1] == 0;
        if (octal && (flags & 1) != 0)
        {
            var prefixed = new byte[text.Length + 1];
            prefixed[0] = (byte)'0';
            text.CopyTo(prefixed, 1);
            text = prefixed;
        }
        if (zeroSuppressed) text[0] = 0;
        bool negative = text[0] == (byte)'-';
        uint digitCount = zeroSuppressed ? 0u : (uint)(text.Length - 1 - (negative ? 1 : 0));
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
