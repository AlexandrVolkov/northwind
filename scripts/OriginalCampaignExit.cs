namespace Northwind;

/// <summary>The leaving of the leader across the edge of the map (LE:1 0x92F1..0x9344 inside the unit machine, and 0x10799..0x107E8, docs/campaign-transition.md): when the unit of the current participant
/// ([esi+3] = [1972]) stands in a cell of the border, the direction is taken in the order north (row 0), west (column 0), south (last row), east (last column) (indexes 0, 6, 4, 2 of the table DS:19C7);
/// the neighbour place is the current one plus the pair of the table (cl, ch = signed bytes), the position of the arrival: along the axis of the step (the pair's non-zero one) <c>(position &amp; 0x10) + 0x20</c>,
/// plus 0xFA0 when the step is not +1; the other coordinate stays. Verified by reading of the code (the machine 9210..95D3 itself is ported in <see cref="OriginalUnitMotion"/>); the call of D12C (the terrain class of the cell, descriptor &amp; 7, equal to 1 forbids)
/// is made by the caller (<c>SkirmishMain.CheckBorderCrossing</c>, <c>Skirmish.TerrainByte</c>).</summary>
public static class OriginalCampaignExit
{
    /// <summary>DS:19C7: the eight steps (dx, dy) of the directions 0..7.</summary>
    public static readonly (int Dx, int Dy)[] Steps = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)];

    /// <summary>9302..932C: the direction of the leaving for the cell (x, y) of the map width × height cells, or -1 when the cell is not on the border.</summary>
    public static int Direction(int cellX, int cellY, int width, int height)
    {
        if (cellY == 0) return 0;
        if (cellX == 0) return 6;
        if (cellY + 1 >= height) return 4;
        if (cellX + 1 >= width) return 2;
        return -1;
    }

    /// <summary>10799..107D7: the neighbour place and the position of the arrival (x, y in pixels) for the direction and the position of the leader.</summary>
    public static (int PlaceX, int PlaceY, uint X, uint Y) Arrival(int direction, int placeX, int placeY, uint x, uint y)
    {
        var (dx, dy) = Steps[direction];
        if (dx == 0) { y = (y & 0x10) + 0x20; if (dy != 1) y += 0xfa0; }
        else { x = (x & 0x10) + 0x20; if (dx != 1) x += 0xfa0; }
        return (placeX + dx, placeY + dy, x, y);
    }
}
