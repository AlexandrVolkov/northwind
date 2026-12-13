namespace Northwind;

/// <summary>Watcom and game entry stubs in LE:1. External procedures run through the host.</summary>
public static class OriginalRuntimeEntries
{
    // 0000: if the debugger continues after INT3, the short jump issues it again.
    public static void Trap(Func<bool> resume)
    {
        while (resume()) { }
    }

    public static uint Initialize(Func<uint, uint, uint> call)
    {
        call(0x14c, 4);
        call(0x40c4, 0);
        call(0x418a, 0);
        foreach (uint address in new uint[] { 0x26f8, 0x285e, 0x6b14, 0x3aab, 0x3c08 })
        {
            uint error = call(address, 0);
            if (error != 0) return error;
        }
        return 0;
    }

    // 451 and 126B both transfer control to the termination path at 482.
    public static uint Start(uint eax, Func<uint, uint, uint> call)
    {
        uint initialized = call(0x5aa, eax);
        return call(0x55a, initialized);
    }

    public static uint FinalizeExit(uint code, Func<uint, uint, uint> invoke)
    {
        uint edx = invoke(0x2d3c, code);
        return invoke(0x2d40, edx);
    }

    // 497..4A1: load the data selector kept in the code segment.
    public static ushort DataSelector(ReadOnlySpan<byte> code) =>
        System.Buffers.Binary.BinaryPrimitives.ReadUInt16LittleEndian(code[0x240..]);

    // AE4 and AFD. The parser already has EDX pointing past the 'h'.
    public static uint Length(Span<byte> descriptor, bool longEntry, byte current, uint eax, uint edx)
    {
        if (longEntry)
        {
            descriptor[20] |= 0x20;
            return unchecked(eax + 1);
        }
        if (current != 'h') return eax;
        descriptor[20] |= 0x10;
        return edx;
    }
}
