using System.Collections.Generic;
using System.Linq;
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
        var list = Select(regions, region, armies, player, scrollX, scrollY).ToList();
        PushApart(list);
        return list;
    }

    /// <summary>1A7AC (OriginalCampaignFlagFit, verified in Unicorn): the flags of the list [B1BC], in the order they were made, are pushed apart; only the lines (handler 1A8D1) are skipped. A bound of 64 passes keeps
    /// the port from the inputs on which the original does not end (a flag at the same place as a neighbour).</summary>
    public static void PushApart(List<Flag> list)
    {
        // The records of the list [B1BC] in the order they were made: flags 1AA12, leader marks 1A901 (the mark of the player's own leader lives in the summary record [B1C0], not in the list: 1A60A), lines 1A8D1 (skipped by the pass).
        var inList = Enumerable.Range(0, list.Count).Where(i => !(list[i].Kind == Kind.Leader && list[i].Own)).ToList();
        if (inList.Count == 0) return;
        const int ListAt = 0xb300;
        var m = new byte[ListAt + 1 + inList.Count * 0x58 + 8];
        BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan(0xb1bc), ListAt);
        m[ListAt] = (byte)inList.Count;
        for (int k = 0; k < inList.Count; k++)
        {
            var f = list[inList[k]]; int at = ListAt + 1 + k * 0x58;
            BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan(at), (uint)f.X);
            BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan(at + 4), (uint)f.Y);
            BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan(at + 0x14), f.Kind switch { Kind.Flag => 0x1aa12u, Kind.Leader => 0x1a901u, _ => OriginalCampaignFlagFit.Label });
        }
        OriginalCampaignFlagFit.Run(m, 64);
        for (int k = 0; k < inList.Count; k++)
        {
            if (list[inList[k]].Kind == Kind.Link) continue;
            int at = ListAt + 1 + k * 0x58;
            list[inList[k]] = list[inList[k]] with { X = BinaryPrimitives.ReadInt32LittleEndian(m.AsSpan(at)), Y = BinaryPrimitives.ReadInt32LittleEndian(m.AsSpan(at + 4)) };
        }
    }

    public static IEnumerable<Flag> Select(byte[] regions, int region, int armies, byte player, int scrollX = 0, int scrollY = 0)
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
