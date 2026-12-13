using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>Watcom D1E, flat memory. The four addresses correspond to EAX, EBX, ECX and EDX at 8B6.</summary>
public static class OriginalFormatDispatch
{
    public readonly record struct Result(uint Address, bool FloatError);

    public static Result Format(Span<byte> memory, uint output, uint descriptor, uint fallback, uint cursor)
    {
        Span<byte> field = memory.Slice(checked((int)descriptor), 28);
        field.Slice(12, 4).Clear();
        char spec = (char)field[21];
        byte flags = field[20];
        bool far = (flags & 0x80) != 0;
        if (spec is 'e' or 'E' or 'g' or 'G' || (spec is 'f' or 'F' && (flags & 16) == 0))
            return new(0x128, true); // D17 -> 1535 -> 4A6 -> 45F, exit code 1.

        uint skip = spec switch
        {
            's' or 'S' or 'p' or 'P' when far => 8,
            's' or 'S' or 'p' or 'P' or 'd' or 'i' or 'u' or 'o' or 'x' or 'X' or 'c' or 'f' or 'F' => 4,
            _ => 0
        };
        uint arg = 0, segment = 0;
        if (skip != 0)
        {
            var slot = memory.Slice(checked((int)cursor), 4);
            uint address = ReadUInt32LittleEndian(slot);
            var args = memory.Slice(checked((int)address), (int)skip);
            arg = ReadUInt32LittleEndian(args);
            if (skip == 8) segment = ReadUInt16LittleEndian(args[4..]);
            if (spec is 's' or 'S')
            {
                if (segment != 0) throw new NotSupportedException("Non-flat string selector");
                var result = OriginalFormatString.Format(field, memory[checked((int)arg)..], arg,
                    memory[checked((int)fallback)..], fallback, arg == 0, address);
                WriteUInt32LittleEndian(slot, result.ArgumentCursor);
                return new(result.ReturnPointer, false);
            }
            WriteUInt32LittleEndian(slot, unchecked(address+skip));
        }

        byte[] text;
        uint offset = 0;
        switch (spec)
        {
            case 'd' or 'i' or 'u' or 'o' or 'x' or 'X':
                (text, offset) = OriginalFormatDecimal.Format(field, arg);
                break;
            case 'f' or 'F':
                (text, offset, _) = OriginalFormatFixed.Format(field, unchecked((int)arg));
                break;
            case 'p' or 'P':
                text = OriginalFormatPointer.Format(field, arg, segment).Text;
                break;
            case 'c':
                text = OriginalFormatChar.Format(field, (byte)arg);
                break;
            default:
                text = OriginalFormatChar.FormatLiteral(field);
                break;
        }
        text.CopyTo(memory[checked((int)output)..]);
        return new(output+offset, false);
    }
}
