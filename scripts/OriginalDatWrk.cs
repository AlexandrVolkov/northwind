using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 loader and object callback. Addresses are offsets in the game's flat memory.</summary>
public static class OriginalDatWrk
{
    public readonly record struct Registers(uint Eax, uint Ebx, uint Edx);

    // 3593..35C2. INT 21h is the host boundary. Carry is not tested between these calls.
    public static Registers Load(Span<byte> memory, int owner, uint data, uint handle,
        Func<Registers, uint> dos)
    {
        uint size = ReadUInt16LittleEndian(memory[checked((int)data)..]);
        uint start = data + 2;
        WriteUInt32LittleEndian(memory[(owner + 4)..], start);
        WriteUInt32LittleEndian(memory[(owner + 13)..], start + size);
        byte count = checked((byte)(size / 171)); // DIV DL raises #DE on quotient overflow.
        memory[owner + 0x55] = count;
        uint eax = dos(new(0x3e00u | count, handle, ((start + size) & 0xffffff00) | 171));
        eax = dos(new((eax & 0xffff0000) | 0x3d00, handle, 0x1c0));
        uint work = ReadUInt32LittleEndian(memory[0x1f31..]);
        WriteUInt32LittleEndian(memory[(owner + 9)..], work);
        return new(eax, eax, work);
    }

    // 433A..434D, including restoration of the caller's ESI.
    public static uint Dispatch(Span<byte> memory, int record, uint work, uint eax, uint esi,
        Action<uint, uint, uint> invoke)
    {
        uint target = unchecked(work + ReadUInt32LittleEndian(memory[(record + 0x3b)..]));
        WriteUInt32LittleEndian(memory[0x19c3..], target);
        invoke(target, (eax & 0xffff00ff) | 0x100, esi);
        return esi;
    }
}
