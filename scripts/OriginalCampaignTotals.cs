using static System.Buffers.Binary.BinaryPrimitives;
using static Northwind.OriginalCampaignRegions;

namespace Northwind;

/// <summary>Statistics only, LE:1 1A38B..1A3D6 and 1A40B..1A490. Input is the region array from section 99h.</summary>
public static class OriginalCampaignTotals
{
    // Call before the flag pass changes the current player's own relation to 1.
    public static void Populate(Span<byte> mark, ReadOnlySpan<byte> regions, int armies, int player)
    {
        if (mark.Length < 0x58) throw new ArgumentException("Expected a 58h-byte campaign mark");
        if (armies is < 0 or > 16) throw new ArgumentOutOfRangeException(nameof(armies));
        if (player is < 0 or >= 16) throw new ArgumentOutOfRangeException(nameof(player));
        var totals = mark.Slice(0x22, 0x22);
        totals.Clear();
        if (armies == 0) return;

        // The original skips the fourth column after each row, including the three scenario 10 cells.
        foreach (int area in (ReadOnlySpan<int>)[0, 1, 2, 4, 5, 6, 8, 9, 10])
        {
            int start = area*Region;
            if (start+Region > regions.Length || (regions[start]&1) == 0) continue;
            var records = regions.Slice(start+1, Region-1);
            var mine = records.Slice(player*Record, Record);
            if (ReadUInt32LittleEndian(mine[0x17..]) <= 0x7cf) continue;
            Add(totals, 0, ReadUInt32LittleEndian(mine[0x64..]));
            Add(totals, 4, ReadUInt32LittleEndian(mine[0x68..]));
            Add(totals, 8, ReadUInt32LittleEndian(mine[0x6c..]));
            Add(totals, 0x0c, ReadUInt32LittleEndian(mine[0x5e..]));
            Add(totals, 0x10, ReadUInt32LittleEndian(mine[0x5a..]));
            totals[0x14] = unchecked((byte)(totals[0x14]+mine[0x62]));
            totals[0x15] = unchecked((byte)(totals[0x15]+mine[0x63]));
            for (int slot = 0; slot < armies; slot++)
            {
                byte relation = mine[1+slot];
                if (relation == 0) continue;
                if (relation == 5) Add(totals, 0x1e, 1);
                var other = records.Slice(slot*Record, Record);
                Add(totals, 0x16, ReadUInt32LittleEndian(other[0x5e..]));
                Add(totals, 0x1a, ReadUInt32LittleEndian(other[0x5a..]));
            }
        }
        foreach (int offset in (ReadOnlySpan<int>)[0x16, 0x1a])
            WriteUInt32LittleEndian(totals[offset..], ReadUInt32LittleEndian(totals[offset..]) >> 1);
    }

    private static void Add(Span<byte> totals, int offset, uint amount) =>
        WriteUInt32LittleEndian(totals[offset..], unchecked(ReadUInt32LittleEndian(totals[offset..])+amount));
}
