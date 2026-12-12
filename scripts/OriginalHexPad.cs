using System.Globalization;
using System.Text;

namespace Northwind;

/// <summary>LE:1 BDB: hexadecimal text padded to the requested width.</summary>
public static class OriginalHexPad
{
    public static byte[] Format(uint value, int width)
    {
        if (width < 0 || width > 64) throw new ArgumentOutOfRangeException(nameof(width));
        const int start = 16;
        byte[] buffer = new byte[start + width + 16];
        byte[] digits = Encoding.ASCII.GetBytes(value.ToString("x", CultureInfo.InvariantCulture));
        digits.CopyTo(buffer, start);
        int source = start + digits.Length, destination = start + width - 1, remaining = width - 1;
        while (source != start)
        {
            source--; remaining--;
            buffer[destination--] = buffer[source];
        }
        int zeroAt = start + remaining;
        while (remaining >= 0)
        {
            remaining--;
            buffer[zeroAt--] = (byte)'0';
        }
        buffer[start + width] = 0;
        return buffer.AsSpan(start, width + 1).ToArray();
    }
}
