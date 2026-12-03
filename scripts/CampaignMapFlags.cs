using Northwind;
using System.Collections.Generic;
using System.Buffers.Binary;

/// <summary>The flags of the campaign map (LE:1 1A499..1A553, 1A22F, docs/campaign-map.md): every army record of every existing region whose population (+17h) is above 7CFh and whose strength (+1Bh) is not zero
/// gets a 16x16 flag at the centre ((+15h + [1F31]) * 1C0h / 180h + 56h, (+16h + [1F35]) * 1C0h / 180h + 0Ch); the sprite is the army number (+22h), the flag of the player's army is marked own (bit 80h).
/// The scroll [1F31]/[1F35] is not found yet and is passed in (0 by default, an adapter noted in docs/campaign-map.md). Not yet verified in Unicorn: the offsets come from the disassembly and the snapshot 10CA0.</summary>
public static class CampaignMapFlags
{
    public readonly record struct Flag(int Region, int Army, int X, int Y, int Sprite, bool Own);

    public static IEnumerable<Flag> Build(byte[] regions, int regionCount, int armies, byte player, int scrollX = 0, int scrollY = 0)
    {
        for (int r = 0; r < regionCount; r++)
        {
            int region = r * OriginalCampaignRegions.Region;
            if ((regions[region] & 1) == 0) continue;
            for (int a = 0; a < armies; a++)
            {
                int rec = region + 1 + a * OriginalCampaignRegions.Record;
                if (BinaryPrimitives.ReadUInt32LittleEndian(regions.AsSpan(rec + 0x17)) <= 0x7cf || regions[rec + 0x1b] == 0) continue;
                yield return new Flag(r, regions[rec], (regions[rec + 0x15] + scrollX) * 0x1c0 / 0x180 + 0x56, (regions[rec + 0x16] + scrollY) * 0x1c0 / 0x180 + 0x0c, regions[rec + 0x22], regions[rec] == player);
            }
        }
    }
}
