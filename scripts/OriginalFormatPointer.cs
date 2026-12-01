using System.Buffers.Binary;

namespace Northwind;

/// <summary>LE:1 D1E p/P pointer branches, with optional segment.</summary>
public static class OriginalFormatPointer
{
    public readonly record struct Result(byte[] Text, uint ArgumentBytes);

    public static Result Format(Span<byte> descriptor, uint pointer, uint segment)
    {
        if (descriptor.Length < 28 || descriptor[0x15] is not ((byte)'p' or (byte)'P'))
            throw new ArgumentException("Expected a p/P format descriptor");
        bool far = (descriptor[0x14] & 0x80) != 0;
        byte[] text;
        if (far)
        {
            byte[] left = OriginalHexPad.Format(segment & 0xffff, 4);
            byte[] right = OriginalHexPad.Format(pointer, 8);
            text = new byte[14];
            left.AsSpan(0, 4).CopyTo(text);
            text[4] = (byte)':';
            right.CopyTo(text, 5);
        }
        else text = OriginalHexPad.Format(pointer, 8);
        if (descriptor[0x15] == (byte)'P') OriginalAsciiCase.Uppercase(text);
        uint requested = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[8..]);
        uint count = far ? 13u : 8u;
        uint padding = requested != uint.MaxValue && requested > count ? requested - count : 0;
        uint width = BinaryPrimitives.ReadUInt32LittleEndian(descriptor[4..]);
        if (width == 0) width = count;
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[4..], unchecked(width - count - padding));
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[8..], count);
        BinaryPrimitives.WriteUInt32LittleEndian(descriptor[0x0c..], padding);
        descriptor[0x14] &= 0xf9;
        if (descriptor[0x16] == (byte)'*') descriptor[0x17] = 0;
        return new Result(text, far ? 8u : 4u);
    }
}
