namespace Northwind;

/// <summary>LE:1 18659. The four LE:3 tables are ordered by shift state, then layout.</summary>
public static class OriginalKeyTranslation
{
    public static byte Translate(byte[][] tables, int layout, ushort scan, ushort previous)
    {
        if ((uint)layout > 1) throw new ArgumentOutOfRangeException(nameof(layout));
        int table = layout + (previous is 0x2a or 0x36 ? 0 : 2);
        return tables[table][scan <= 0x53 ? scan : 0];
    }
}
