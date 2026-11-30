namespace Northwind;

/// <summary>LE:1 1167/15D0: uppercase ASCII letters in a zero-terminated byte string.</summary>
public static class OriginalAsciiCase
{
    public static void Uppercase(Span<byte> value)
    {
        for (int index = 0; index < value.Length; index++)
        {
            byte current = value[index];
            if (current == 0) return;
            if (current is >= (byte)'a' and <= (byte)'z') value[index] = (byte)(current - 32);
        }
        throw new ArgumentException("String terminator is outside the supplied span");
    }
}
