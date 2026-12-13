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
        byte state = memory[checked((int)(esi + 0x14))];
        uint bl = (uint)(state & 0x40);
        uint eax = (uint)(state & 7);
        uint bh = (ebx >> 8) & 0xff;
        if (eax == 0)
        {
            memory[checked((int)(esi + 0x0f))] |= 2;
            bh = memory[checked((int)(esi + 0x19))];
            if (bh == memory[checked((int)(edi + 0x45))]) memory[checked((int)(esi + 0x0f))] &= 0xfd;
        }
        uint edx = unchecked(table + ReadUInt32LittleEndian(memory[checked((int)(table + eax * 4))..]));
        WriteUInt32LittleEndian(memory[0x50e..], edx);
        return new(eax, (ebx & 0xffff0000) | (bh << 8) | bl, edx, edi, table + 0x18);
    }

    /// <summary>C88C..C8C7: prepares, calls the handler (true = ZF set) and answers whether the script goes on at C8C9 (ZF) rather than jumping to C8E0.</summary>
    public static bool Dispatch(Span<byte> memory, uint esi, uint ebx, uint table, Func<Entry, bool> handler) => handler(Prepare(memory, esi, ebx, table));
}
