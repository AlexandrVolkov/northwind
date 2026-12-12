using System.Buffers.Binary;

namespace Northwind;

/// <summary>Campaign map records in the byte-counted list at DS:B1BC.</summary>
public static class OriginalCampaignMarks
{
    public const int Size = 0x58, Settlement = 0x1aa12, Leader = 0x1a901, Link = 0x1a8d1;

    // 1A71F with an existing list. Storage allocation belongs to the caller.
    public static Span<byte> Append(Span<byte> list)
    {
        var mark = list.Slice(1 + list[0] * Size, Size);
        list[0] = unchecked((byte)(list[0] + 1));
        return mark;
    }

    static void Put(Span<byte> mark, int offset, uint value) =>
        BinaryPrimitives.WriteUInt32LittleEndian(mark[offset..], value);

    static uint Scale(int coordinate, uint shift) =>
        checked((uint)(unchecked((uint)coordinate + shift) * 448UL / 384));

    static void Place(Span<byte> mark, int x, int y, uint dx, uint dy, uint sprite, uint handler)
    {
        Put(mark, 0, Scale(x, dx) + 86);
        Put(mark, 4, Scale(y, dy) + 12);
        Put(mark, 8, 16);
        Put(mark, 12, 16);
        Put(mark, 16, sprite);
        Put(mark, 20, handler);
    }

    // 1A553. Army index and portrait are independent.
    public static void AddFlag(Span<byte> list, ReadOnlySpan<byte> army, uint address, byte player, uint dx, uint dy)
    {
        var mark = Append(list);
        Place(mark, army[0x15], army[0x16], dx, dy, army[0x22], Settlement);
        Put(mark, 0x18, address + 0x37);
        Put(mark, 0x1c, address + 0x23);
        mark[0x20] = army[0x22];
        mark[0x21] = army[0] == player ? (byte)0x80 : (byte)0;
        army.Slice(0x1c, 4).CopyTo(mark[0x22..]);
        mark[0x26] = army[0x1b];
        army.Slice(0x4b, 4).CopyTo(mark[0x27..]);
        army.Slice(0x53, 4).CopyTo(mark[0x2b..]);
        army.Slice(0x4f, 4).CopyTo(mark[0x2f..]);
    }

    // 1A60A. The player's record at B1C0 already holds summary fields.
    public static void AddLeader(Span<byte> list, Span<byte> summary, ReadOnlySpan<byte> army,
        uint address, byte player, uint dx, uint dy)
    {
        bool own = army[0] == player;
        var mark = own ? summary : Append(list);
        if (!own) mark[0x21] = 0;
        Place(mark, army[0x20], army[0x21], dx, dy, 32u + army[0], Leader);
        Put(mark, 0x1c, address + 0x23);
    }

    // 1A69B. Truncate the midpoint in world coordinates before scaling.
    public static void AddLink(Span<byte> list, ReadOnlySpan<byte> a, ReadOnlySpan<byte> b, uint dx, uint dy) =>
        Place(Append(list), (a[0x15] + b[0x15]) / 2, (a[0x16] + b[0x16]) / 2, dx, dy, 52, Link);
}
