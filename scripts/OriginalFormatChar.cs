using System.Buffers.Binary;

namespace Northwind;

/// <summary>The 'c' branch of LE:1 D1E, including descriptor changes.</summary>
public static class OriginalFormatChar
{
    public static byte[] Format(Span<byte> descriptor, byte character)
    {
        if (descriptor.Length < 28 || descriptor[0x15] != (byte)'c')
            throw new ArgumentException("Expected a character format descriptor");
        uint width = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[4..]);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[4..], unchecked(width - 1));
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[8..], 1);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[0x0c..], 0);
        descriptor[0x14] &= 0xf9;
        if (descriptor[0x16] == (byte)'*') descriptor[0x17] = 0;
        return [character, 0];
    }

    /// <summary>Fallback for a format specifier not recognized by LE:1 D1E.</summary>
    public static byte[] FormatLiteral(Span<byte> descriptor)
    {
        if (descriptor.Length < 28)
            throw new ArgumentException("Expected a format descriptor");
        byte symbol = descriptor[0x15];
        if ("cdiuoxXfFeEgGsSpP"u8.Contains(symbol))
            throw new ArgumentException("Expected an unrecognized format specifier");
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[4..], uint.MaxValue);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[8..], 1);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[0x0c..], 0);
        descriptor[0x14] &= 0xf9;
        if (descriptor[0x16] == (byte)'*') descriptor[0x17] = 0;
        return [symbol, 0];
    }
}
