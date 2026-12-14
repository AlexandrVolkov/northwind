using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>A758 with templates from the DAT header. Pool offsets and the participant's
/// First (absolute), End and Hint (relative) stay in the caller's AllocMemory.</summary>
public static class OriginalPoolAllocator
{
    public static void LoadArmy(AllocMemory m, byte army, ReadOnlySpan<byte> dat, uint wrkBase)
    {
        const int stride = 0xab;
        int size = ReadUInt16LittleEndian(dat);
        if (size % stride != 0 || size > dat.Length-2 || size/stride > 255)
            throw new InvalidDataException("Invalid DAT template table");
        int count = size/stride;
        m.WrkBase[army] = wrkBase;
        m.Size[army] = new byte[count];
        m.Script[army] = new uint[count];
        m.Flags[army] = new uint[count];
        m.Hp[army] = new byte[count];
        m.Frame[army] = new ushort[count];
        for (int i = 0; i < count; i++)
        {
            var row = dat.Slice(2+i*stride, stride);
            m.Size[army][i] = row[0];
            m.Script[army][i] = ReadUInt32LittleEndian(row[0x3b..]);
            m.Flags[army][i] = ReadUInt32LittleEndian(row[0x40..]);
            m.Hp[army][i] = row[0x45];
            m.Frame[army][i] = ReadUInt16LittleEndian(row[0x48..]);
        }
    }

    public static (bool Ok, uint Record) Allocate(AllocMemory m, byte army, byte owner, byte template,
        byte layer, uint x, uint y, uint eax, uint[] args, Action<uint, uint, uint, uint, uint> init)
    {
        if (args.Length < 3) throw new ArgumentException("A758 needs three stack arguments", nameof(args));
        if (m.Size[army][template] < 0x21)
            throw new InvalidDataException("Template too small for the common object header");
        return OriginalObjectAllocator.Allocate(m, army, owner, template, layer, x, y, eax, args, init);
    }
}
