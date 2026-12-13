namespace Northwind;

/// <summary>LE:1 1E048..1E098, source and destination already adjusted vertically.</summary>
public static class OriginalClippedRows
{
    public readonly record struct End(int Source, int Destination);

    public static End Draw(ReadOnlySpan<byte> source, Span<byte> screen, ReadOnlySpan<byte> table,
        int src, int dest, byte width, byte height, byte visibleLeft, byte skipRight, bool rejected)
    {
        if (rejected) return new(src, dest);
        int count = visibleLeft != 0 ? visibleLeft : width - skipRight;
        if (count <= 0 || count > width || height == 0) throw new ArgumentOutOfRangeException(nameof(width));
        int skip = visibleLeft != 0 ? width - count : 0;
        for (int y = 0; y < height; y++)
        {
            var row = source.Slice(src+skip, count);
            var output = screen.Slice(dest, count);
            for (int x = 0; x < count; x++) output[x] = table[row[x]];
            src += width;
            dest += 640;
        }
        return new(src, dest);
    }
}
