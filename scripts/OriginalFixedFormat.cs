using System.Globalization;
using System.Text;

namespace Northwind;

/// <summary>LE:1 C3C: signed 16.16 fixed-point decimal output.</summary>
public static class OriginalFixedFormat
{
    private static readonly ulong[] PowersOfTen = [1, 10, 100, 1000, 10000, 100000, 1000000, 10000000, 100000000, 1000000000];

    public static (byte[] Text, int Precision) Format(int fixedValue, int precision)
    {
        if (precision == -1) precision = 4;
        if (precision < 0 || precision >= PowersOfTen.Length) throw new ArgumentOutOfRangeException(nameof(precision));
        ulong magnitude = fixedValue < 0 ? (ulong)(-(long)fixedValue) : (ulong)fixedValue;
        ulong scale = PowersOfTen[precision];
        ulong rounded = (magnitude * scale + 0x8000ul) >> 16;
        ulong whole = rounded / scale, fraction = rounded % scale;
        string value = (fixedValue < 0 ? "-" : "") + whole.ToString(CultureInfo.InvariantCulture);
        if (precision != 0) value += "." + fraction.ToString($"D{precision}", CultureInfo.InvariantCulture);
        return (Encoding.ASCII.GetBytes(value + "\0"), precision);
    }
}
