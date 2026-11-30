namespace Northwind;

/// <summary>LE:1 156C: unsigned 32-bit number to a null terminated radix string.</summary>
public static class OriginalRadixFormat
{
    private static ReadOnlySpan<byte> Digits => "0123456789abcdefghijklmnopqrstuvwxyz"u8;

    public static byte[] Format(uint value, int radix)
    {
        if (radix < 2 || radix > 36)
            throw new ArgumentOutOfRangeException(nameof(radix));
        Span<byte> reversed = stackalloc byte[32];
        int count = 0;
        do
        {
            reversed[count++] = Digits[(int)(value % (uint)radix)];
            value /= (uint)radix;
        } while (value != 0);
        var result = new byte[count + 1];
        for (int i = 0; i < count; i++)
            result[i] = reversed[count - 1 - i];
        return result;
    }
}
