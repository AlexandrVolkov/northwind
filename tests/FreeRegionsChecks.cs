using System.Buffers.Binary;
using Northwind;

public partial class TestRunner
{
    /// <summary>FS:18B = 11CC9 over the campaign table (OriginalFreeRegions): an area counts for the participant AL when every army entry is settled for it — population +17 at most 7CFh,
    /// or the flag +59, or the entry is the participant itself, or its relation +1 + AL is 3 or 4 (allies); an area without bit 0 is skipped.</summary>
    private void FreeRegionsChecks()
    {
        const int R = OriginalCampaignRegions.Region, E = OriginalCampaignRegions.Record;
        var regions = new byte[CampaignState.Columns * CampaignState.Rows * R];
        void Entry(int region, int army, uint people, byte settled = 0, byte relationTo2 = 0)
        {
            int at = region * R + 1 + army * E;
            regions[at] = (byte)army; BinaryPrimitives.WriteUInt32LittleEndian(regions.AsSpan(at + 0x17), people); regions[at + 0x59] = settled; regions[at + 1 + 2] = relationTo2;
        }
        for (int r = 0; r < 6; r++) regions[r * R] = 1;   // areas 0..5 exist, 6..11 do not
        for (int r = 0; r < 12; r++) for (int a = 0; a < 8; a++) Entry(r, a, 0);
        Entry(1, 5, 0x7d0);                      // an army present in area 1 and hostile to participant 2: area 1 is not free
        Entry(2, 5, 0x7d0, settled: 1);          // settled (+59): free
        Entry(3, 5, 0x7d0, relationTo2: 3);      // allied (3): free
        Entry(4, 5, 0x7d0, relationTo2: 4);      // allied (4): free
        Entry(5, 2, 0x7d0);                      // the participant's own army: free
        Entry(7, 5, 0x7d0);                      // area 7 does not exist (bit 0 clear): not counted at all
        byte count = OriginalFreeRegions.Count(regions, 12, 8, 2);
        Check(count == 5, $"FS:18B counts the areas free for the participant: 0, 2, 3, 4, 5 of the six existing ({count})");
        Check(OriginalFreeRegions.Count(regions, 12, 8, 5) == 5, "For participant 5 its own entries are free, area 5 (army 2 present, no relation to 5) is not");
        Check(OriginalFreeRegions.Count(regions, 0, 8, 2) == 0, "Outside the campaign (no table) FS:18B gives 0");
    }
}
