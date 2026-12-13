using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 C88C..C8C9, FS:41: the action dispatcher of the buildings (docs/building-command-lifecycle.md). The call to it is followed by an inline table of six
/// relative handler offsets; the state +14 &amp; 7 picks one (states 6 and 7 read past the table, as in the original). Verified against the original x86 by
/// tools/verify_building_dispatch.py (tests/fixtures/building-dispatch.json).</summary>
public static class OriginalBuildingDispatch
{
    /// <summary>The registers and the return address the handler sees.</summary>
    public readonly record struct Entry(uint Eax, uint Ebx, uint Edx, uint Edi, uint Return);

    /// <summary>C88C..C8C1 before the indirect call. <paramref name="table"/> is the caller's return address ([esp]), where the table lies; <paramref name="memory"/> is flat.</summary>
    public static Entry Prepare(Span<byte> memory, uint esi, uint ebx, uint table)
    {
        uint edi = ReadUInt32LittleEndian(memory[0x1c49..]);
        var (eax, ebxOut) = Front(memory.Slice(checked((int)esi), 0x1a), memory[checked((int)(edi + 0x45))], ebx);
        uint edx = unchecked(table + ReadUInt32LittleEndian(memory[checked((int)(table + eax * 4))..]));
        WriteUInt32LittleEndian(memory[0x50e..], edx);
        return new(eax, ebxOut, edx, edi, table + 0x18);
    }

    /// <summary>C89B..C8B4 on the record alone: the state (EAX = +14 &amp; 7) and EBX (BL = +14 &amp; 40h; for the state 0 BH = +19, otherwise BH is kept),
    /// with bit 2 of +0F set for the state 0 and cleared again when +19 equals <paramref name="template45"/> ([[1C49]+45], the template of the object).</summary>
    public static (uint Eax, uint Ebx) Front(Span<byte> record, byte template45, uint ebx)
    {
        byte state = record[0x14];
        uint eax = (uint)(state & 7), bh = (ebx >> 8) & 0xff;
        if (eax == 0)
        {
            record[0x0f] |= 2;
            bh = record[0x19];
            if (bh == template45) record[0x0f] &= 0xfd;
        }
        return (eax, (ebx & 0xffff0000) | (bh << 8) | (uint)(state & 0x40));
    }

    /// <summary>C88C..C8C7: prepares, calls the handler (true = ZF set) and answers whether the script goes on at C8C9 (ZF) rather than jumping to C8E0.</summary>
    public static bool Dispatch(Span<byte> memory, uint esi, uint ebx, uint table, Func<Entry, bool> handler) => handler(Prepare(memory, esi, ebx, table));
}
