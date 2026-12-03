using System.Collections.Generic;
using System.Buffers.Binary;
using Northwind;

/// <summary>The marks of the campaign map of one region (LE:1 1A3E3, 1A40B, 1A499..1A60A, 1A69B, 1A22F; docs/campaign-map.md). The region is drawn only if it exists, the army of the player in it is above 7CFh in population (+17h) and
/// its record holds the relations of the player (+1..10h). Then, for every army record: the army of the player (after the lines to its enemies, 1A69B) is marked known; a known army above 7CFh gets a flag 16x16 at
/// ((+15h + [1F31]) * 1C0h / 180h + 56h, (+16h + [1F35]) * 1C0h / 180h + 0Ch) if its strength (+1Bh) is not zero (sprite = +22h, 1A553; the own flag has bit 80h), and a mark of its leader (sprite 20h + army, 1A60A) at the cell (+20h, +21h) if that is not zero.
/// A line (sprite 34h) joins the flags of the player and of every enemy (relation 2) that has a flag, at the middle point. The scroll [1F31]/[1F35] is not found yet and is passed in (0 by default, an adapter noted in docs/campaign-map.md).
/// Not yet verified in Unicorn: the offsets come from the disassembly and the snapshot 10CA0.</summary>
public static class CampaignMapFlags
{
    public enum Kind { Flag, Leader, Link }
    public readonly record struct Flag(int Region, int Army, int X, int Y, int Sprite, bool Own, Kind Kind = Kind.Flag);

    private static (int X, int Y) Scale(int x, int y, int scrollX, int scrollY) => ((x + scrollX) * 0x1c0 / 0x180 + 0x56, (y + scrollY) * 0x1c0 / 0x180 + 0x0c);   // 1A22F: mul, div

    public static IEnumerable<Flag> Build(byte[] regions, int region, int armies, byte player, int scrollX = 0, int scrollY = 0)
    {
        int first = region * OriginalCampaignRegions.Region;
        if (first < 0 || first + OriginalCampaignRegions.Region > regions.Length || (regions[first] & 1) == 0 || armies == 0) yield break;
        int Rec(int army) => first + 1 + army * OriginalCampaignRegions.Record;
        uint Pop(int rec) => BinaryPrimitives.ReadUInt32LittleEndian(regions.AsSpan(rec + 0x17));
        bool Flagged(int rec) => Pop(rec) > 0x7cf && regions[rec + 0x1b] != 0;
        int mine = Rec(player);
        if (Pop(mine) <= 0x7cf) yield break;
        var known = regions.AsSpan(mine + 1, 0x10).ToArray();
        for (int a = 0; a < armies; a++)
        {
            int rec = Rec(a); int army = regions[rec];
            if (army == player)
            {
                for (int k = 0; k < armies; k++)
                {
                    if (k == player || known[k] != 2) continue;
                    int other = Rec(k);
                    if (!Flagged(other) || !Flagged(mine)) continue;
                    var (x, y) = Scale((regions[mine + 0x15] + regions[other + 0x15]) >> 1, (regions[mine + 0x16] + regions[other + 0x16]) >> 1, scrollX, scrollY);
                    yield return new Flag(region, k, x, y, 0x34, false, Kind.Link);
                }
                known[player] = 1;
            }
            if (known[army] == 0) continue;
            int r = Rec(army);
            if (Pop(r) <= 0x7cf) continue;
            if (regions[r + 0x1b] != 0)
            {
                var (x, y) = Scale(regions[r + 0x15], regions[r + 0x16], scrollX, scrollY);
                yield return new Flag(region, army, x, y, regions[r + 0x22], army == player);
            }
            if (regions[r + 0x20] != 0 || regions[r + 0x21] != 0)
            {
                var (x, y) = Scale(regions[r + 0x20], regions[r + 0x21], scrollX, scrollY);
                yield return new Flag(region, army, x, y, 0x20 + army, army == player, Kind.Leader);
            }
        }
    }
}
