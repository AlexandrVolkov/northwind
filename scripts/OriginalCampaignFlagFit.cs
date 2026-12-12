using System.Buffers.Binary;
namespace Northwind;

/// <summary>The push-apart of the flags of the campaign map (LE:1 1A7AC..1A83D, with 1A83E and C331; docs/campaign-map.md). The list at [B1BC] is a count byte and records of 0x58 bytes (x +0, y +4,
/// the handler +0x14; records whose handler is 1A8D1, the label of the army, are skipped). For every other flag 1A83E looks for a flag within 16 (the larger coordinate distance, C331) of its place;
/// when there is one, the flag is moved to the corner (x∓16, y±16) of that neighbour that lies farther from it, and the pass starts again while any flag moved. ESI (the window record) and the
/// registers are kept. Verified with tests/fixtures/campaign-flagfit.json (tools/verify_campaign_flagfit.py; the original loops for ever on some inputs: those are not in the fixture).</summary>
public static class OriginalCampaignFlagFit
{
    public const uint Label = 0x1a8d1;

    /// <summary>C331: the larger of the two coordinate distances.</summary>
    public static uint Distance(uint x1, uint y1, uint x2, uint y2)
    {
        uint a = unchecked(x1 - x2); if ((int)a < 0) a = unchecked((uint)-(int)a);
        uint b = unchecked(y1 - y2); if ((int)b < 0) b = unchecked((uint)-(int)b);
        return a > b ? a : b;
    }

    /// <summary>1A83E: the first flag (not a label, not at the point itself) within 16 of (x, y): its record, or 0.</summary>
    public static uint Near(byte[] m, uint x, uint y)
    {
        uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(m.AsSpan((int)at));
        uint edi = G(0xb1bc); uint count = m[edi]; if (count == 0) return 0;
        for (edi++; count > 0; count--, edi += 0x58)
        {
            if (G(edi + 0x14) == Label) continue;
            uint cx = G(edi), cy = G(edi + 4);
            if (x == cx && y == cy) continue;
            if (Distance(x, y, cx, cy) < 0x10) return edi;
        }
        return 0;
    }

    /// <summary>1A7AC: <paramref name="maxPasses"/> bounds the passes (the original has no bound).</summary>
    public static void Run(byte[] m, int maxPasses = int.MaxValue)
    {
        uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(m.AsSpan((int)at));
        void P(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan((int)at), v);
        for (int pass = 0; pass < maxPasses; pass++)
        {
            uint edi = G(0xb1bc); uint count = m[edi]; if (count == 0) return;
            bool moved = false;
            for (edi++; count > 0; count--, edi += 0x58)
            {
                if (G(edi + 0x14) == Label) continue;
                uint esi = Near(m, G(edi), G(edi + 4)); if (esi == 0) continue;
                uint sx = G(esi), sy = G(esi + 4), x = G(edi), y = G(edi + 4);
                uint first = Distance(sx - 0x10, sy + 0x10, x, y), second = Distance(sx + 0x10, sy - 0x10, x, y);
                if (first < second) { P(edi, sx - 0x10); P(edi + 4, sy + 0x10); } else { P(edi, sx + 0x10); P(edi + 4, sy - 0x10); }
                moved = true;
            }
            if (!moved) return;
        }
    }
}
