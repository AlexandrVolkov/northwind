namespace Northwind;

public readonly record struct MineDeposit(byte Type, int Count, uint Remaining);

/// <summary>Bounded ARMY__02.WRK 5DC..61A / LE:1 B3F7 deposit initialization.</summary>
public static class OriginalMineRules
{
    public static MineDeposit Initialize(ReadOnlySpan<uint> cells, int width, int height, uint rawX, uint rawY)
    {
        if (width <= 0 || height <= 0 || width > 255 || height > 255 || cells.Length != width * height)
            throw new ArgumentException("Invalid source map");
        int first = Count(cells, width, height, rawX, rawY, 1), second = Count(cells, width, height, rawX, rawY, 2);
        byte type = (byte)(second > first ? 2 : 1);
        int count = Math.Max(first, second);
        return new(type, count, (uint)count << 11);
    }

    /// <summary>FS:59 = B3F7 with AH = 1 (the 3×3 square round the cell of the point): the count of the cells whose ore kind (the cell's third byte) is <paramref name="kind"/>; the mine script 524 asks it for the kinds 1 and 2.</summary>
    public static int Count(ReadOnlySpan<uint> cells, int width, int height, uint rawX, uint rawY, byte kind)
    {
        int cx = (int)(rawX >> 5), cy = (int)(rawY >> 5);
        if (cx < 0 || cy < 0 || cx >= width || cy >= height) throw new ArgumentOutOfRangeException(nameof(rawX));
        int count = 0;
        for (int y = Math.Max(0, cy - 1); y <= Math.Min(height - 1, cy + 1); y++)
        for (int x = Math.Max(0, cx - 1); x <= Math.Min(width - 1, cx + 1); x++)
            if ((byte)(cells[y * width + x] >> 16) == kind) count++;
        return count;
    }
}
