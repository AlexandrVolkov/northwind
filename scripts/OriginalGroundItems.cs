using System.Buffers.Binary;

namespace Northwind;

public static partial class OriginalObjectScripts
{
    // ARMY__00.DAT +3B, in the same order as the WRK replay.
    private static int GroundEntry(uint script) => script switch
    {
        0x86 => 0, 0xf1 => 1, 0xfb => 2, 0x105 => 3, 0x10f => 4, 0x120 => 5,
        0x131 => 6, 0x142 => 7, 0x153 => 8, 0x164 => 9, 0x1f2 => 10,
        0x203 => 11, 0x214 => 12, 0x488 => 13, 0x29b => 14, 0x311 => 15,
        0x3f0 => 16, 0x46a => 17, 0x477 => 18, 0x499 => 19,
        _ => throw new ArgumentOutOfRangeException(nameof(script))
    };

    /// <summary>True for the ARMY__00 scripts (DAT+3B) of the objects that hold an item on the ground (the entries of <see cref="GroundEntry"/>).</summary>
    public static bool IsGroundItemScript(uint script) => script is 0x86 or 0xf1 or 0xfb or 0x105 or 0x10f or 0x120 or 0x131 or 0x142 or 0x153 or 0x164 or 0x1f2
        or 0x203 or 0x214 or 0x488 or 0x29b or 0x311 or 0x3f0 or 0x46a or 0x477 or 0x499;

    /// <summary>A758 saves ESI. Its [ESP+8] is the return address of 12546 (125B7), passed to AH=0 in EBX.</summary>
    public static (bool Created, uint Reference) CreateGroundItem(AllocMemory memory, byte owner,
        byte template, byte layer, uint x, uint y)
    {
        int entry = GroundEntry(memory.Script[0][template]);
        return OriginalObjectAllocator.Allocate(memory, 0, owner, template, layer, x, y, 0, [0x125b7, 0, 0],
            (_, bx, _, _, reference) => InitGroundItem(memory.Pool.AsSpan((int)reference), entry, (byte)bx));
    }

    public static ushort GroundItem(IObjectScriptWorld world, byte[] record, int ah, uint script, byte bl = 0)
        => Pickup(world, record, ah, GroundEntry(script), bl);

    /// <summary>AH=8. The caller has already checked the live target and DAT flag 20000h.</summary>
    public static byte TakeGroundItem(Span<byte> record)
    {
        byte item = record[0x31];
        record[0x31] = record[0x19] = 0;
        return item;
    }

    private static void InitGroundItem(Span<byte> r, int entry, byte bl)
    {
        r[0x31] = entry == 15 ? (byte)(r[0x0e] + 8) : PickupItems[entry];
        if (entry <= 8)
        {
            ushort frame = BinaryPrimitives.ReadUInt16LittleEndian(r[1..]);
            BinaryPrimitives.WriteUInt16LittleEndian(r[1..], (ushort)(frame + ((bl & 7) >> 1)));
        }
        r[0x19] = 0x64;
    }

    /// <summary>The map objects that hold an item (ARMY__00.WRK 86..4F3): the staffs of the hermits (86, F1..153: the item +31, the frame shifted by (BL & 7)/2), the stones (164, 1F2, 203),
    /// the crystal ball (214, 488), the disease (29B), the manuscripts (311), the lightnings (3F0, 46A, 477) and the jug of the phantom (499). AH = 0 gives the item and the health 64h; AH = 8 (a
    /// visitor) hands the item over and empties the object; AH = 1 claims the square after the redraw (FS:157), animates the object and fades it after the health is gone (the removal after FAh).
    /// <paramref name="entry"/> numbers the entry points of tests/fixtures/obj-itemobj.json. Returns AX as the original leaves it.</summary>
    public static readonly byte[] PickupItems = [0x0a, 0x0b, 0x07, 0x08, 0x09, 0x15, 0x16, 0x17, 0x0d, 0x14, 0x06, 0x0c, 0x0e, 0x10, 0x13, 0, 0x1f, 0x20, 0x21, 0x23];
    public static ushort Pickup(IObjectScriptWorld w, byte[] r, int ah, int entry, byte bl)
    {
        bool staff = entry <= 8, stone = entry is 9 or 10 or 11, ball = entry is 12 or 13, disease = entry == 14, lightning = entry is 16 or 17 or 18;
        if (ah == 0) { InitGroundItem(r, entry, bl); return 0; }
        if (ah == 8) return TakeGroundItem(r);
        if (ah != 1) return (ushort)(ah << 8);
        if ((r[0x14] & 0x80) != 0)
        {
            if (staff) r[0x20] = 0;
            uint claimed = w.Claim(w.Reference(r), 0, 0);
            if (claimed != 0) return 0x100;
            r[0x14] = 0; if (staff) r[0x20] = 0xff;
        }
        bool alive = (sbyte)r[0x19] > 0;
        if (alive)
        {
            if (stone)
            {
                ushort bx = w.TemplateBase;
                if (Word(r, 1) == bx && (w.Tick & 0x7f) != 0) return 0x100;
                if ((w.Tick & 1) != 0) return 0x100;
                Word(r, 1, (ushort)(Word(r, 1) + 1));
                if (Word(r, 1) == (ushort)(bx + 6)) Word(r, 1, bx);
            }
            else if (ball)
            {
                if (Word(r, 1) == 0x1bb && (w.Tick & 0x7f) != 0) return 0x100;
                if ((w.Tick & 1) != 0) return 0x100;
                Word(r, 1, (ushort)(Word(r, 1) + 1));
                if (Word(r, 1) == 0x1c0) Word(r, 1, 0x1bb);
            }
            else if (disease)
            {
                if ((w.Tick & 1) != 0) return 0x100;
                Word(r, 1, (ushort)(Word(r, 1) + 1));
                if (Word(r, 1) == 0x1c5) Word(r, 1, 0x1c0);
            }
            else if (lightning)
            {
                if ((w.Tick & 1) != 0) return 0x100;
                Word(r, 1, (ushort)(Word(r, 1) + 1)); r[0x15]++;
                if (r[0x15] == 8) { r[0x15] = 0; Word(r, 1, (ushort)(Word(r, 1) - 8)); }
            }
            return 0x100;
        }
        r[0x19]--;
        if (r[0x19] > 0xfa) return 0x100;
        w.Remove(r); return 0x100;
    }
}
