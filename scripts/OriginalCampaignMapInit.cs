using System;
using System.Buffers.Binary;
namespace Northwind;

/// <summary>The services of the load of the campaign map window that are not ported here: 1C399 (the name of the picture, EAX = the buffer), 14ADE (a block of ECX bytes: 0 = failure), 1A71F (the window record: 0 = failure),
/// F8E1 (the record 0x99 of the save file opens: false = failure), F995 (a read of ECX bytes to EDX), F967 (close) and 1A3E3 (one square of the grid 3x3: EAX the running number, ECX = row and column counters).</summary>
public interface ICampaignMapWorld
{
    void Name(uint eax);
    uint Alloc(uint ecx);
    uint Window();
    bool Open(uint edx);
    void Read(uint ecx, uint edx);
    void Close();
    void Square(uint eax, uint ecx);
}

/// <summary>The load of the campaign map window (LE:1 1A24E..1A3E2, docs/campaign-map.md): the name of the picture is copied (8 bytes 1EF0 → 9FB2, 1C399), the block of the regions is allocated and cleared
/// (columns [AFBC] × rows [AFBD] regions of 0x841 bytes; the 16-bit product is kept as the size, the low byte as the count [AFB7], so a grid over 255 squares reads less than it allocates), the window record
/// (1A71F) gets its size 16×16, the drawing handler 1A901 and the values of the participant [1972] from the tables C9CD/C9D9/C9E5/C9F1; then the record 0x99 is read (header 0x19, grid 0x200, regions), the
/// nine squares are drawn (3 rows × 3 columns, 0x80 apart) and two fields of the window are halved. True = CF (a failure; the registers are kept). Verified with tests/fixtures/campaign-mapinit.json (tools/verify_campaign_mapinit.py).</summary>
public static class OriginalCampaignMapInit
{
    public const uint Key = 0x99;

    public static bool Load(byte[] m, ICampaignMapWorld world)
    {
        uint G(uint at) => BinaryPrimitives.ReadUInt32LittleEndian(m.AsSpan((int)at));
        void P(uint at, uint v) => BinaryPrimitives.WriteUInt32LittleEndian(m.AsSpan((int)at), v);
        Array.Copy(m, 0x1ef0, m, 0x9fb2, 8);
        world.Name(0x9fb2);
        P(0xafb8, 0);
        uint product = (uint)m[0xafbc] * m[0xafbd] & 0xffff;       // MUL AH: AX
        m[0xafb7] = (byte)product;
        uint size = unchecked(product * 0x841);
        uint block = world.Alloc(size);
        if (block == 0) return true;
        P(0xafb8, block);
        Array.Clear(m, (int)block, (int)size);
        P(0xb1c0, 0); P(0xb1bc, 0);
        uint w = world.Window();
        if (w == 0) return true;
        P(0xb1c0, w);
        P(w + 8, 0x10); P(w + 0xc, 0x10); P(w + 0x14, 0x1a901);
        uint who = m[0x1972];
        P(w, G(0xc9cd + who * 4)); P(w + 4, G(0xc9d9 + who * 4)); m[w + 0x20] = (byte)G(0xc9f1 + who * 4);
        P(w + 0x10, who + 0x20); P(w + 0x1c, G(0xc9e5 + who * 4));
        if (!world.Open(Key)) return true;
        world.Read(0x19, 0xafbc);
        world.Read(0x200, 0xafbc);
        world.Read((uint)m[0xafb7] * 0x841, G(0xafb8));
        world.Close();
        P(0x1f35, 0); uint eax = 0;
        for (uint row = 3; row > 0; row--)
        {
            P(0x1f31, 0);
            for (uint col = 3; col > 0; col--) { world.Square(eax, row << 8 | col); eax++; P(0x1f31, G(0x1f31) + 0x80); }
            eax++; P(0x1f35, G(0x1f35) + 0x80);
        }
        uint s = G(0xb1c0) + 0x22;
        P(s + 0x16, G(s + 0x16) >> 1); P(s + 0x1a, G(s + 0x1a) >> 1);
        return false;
    }
}
