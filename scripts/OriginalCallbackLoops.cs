using System.IO;
using static System.Buffers.Binary.BinaryPrimitives;

namespace Northwind;

/// <summary>LE:1 callback tables. The caller supplies the bodies of the indirect calls.</summary>
public static class OriginalCallbackLoops
{
    public static void Initialize(Span<byte> table, byte threshold, Action<uint> invoke)
    {
        table = table[..12];
        while (true)
        {
            int selected = -1;
            byte lowest = threshold;
            for (int i = 0; i < table.Length; i += 6)
            {
                if (table[i] == 2 || table[i + 1] > lowest) continue;
                selected = i;
                lowest = table[i + 1];
            }
            if (selected < 0) return;
            uint target = ReadUInt32LittleEndian(table[(selected + 2)..]);
            if (target != 0) invoke(target);
            table[selected] = 2;
        }
    }

    // E559 reloads the end pointer after every call. The callback may clobber ESI.
    public static void Panel(ReadOnlySpan<byte> memory, Action<uint, uint> invoke)
    {
        for (uint entry = 0x7f2; entry < ReadUInt32LittleEndian(memory[0xdce..]); entry += 30)
            invoke(entry, ReadUInt32LittleEndian(memory[(checked((int)entry) + 12)..]));
    }

    // 18EC5 reads the stride again AFTER the call. Only FFFF_FFFF terminates the list.
    public static void Menu(ReadOnlySpan<byte> memory, uint entry, Action<uint, uint> invoke)
    {
        while (true)
        {
            var record = memory[checked((int)entry)..];
            if (ReadUInt32LittleEndian(record) == uint.MaxValue) return;
            invoke(entry, ReadUInt32LittleEndian(record[6..]));
            uint stride = ReadUInt32LittleEndian(record);
            if (stride == 0) throw new InvalidDataException("Menu callback did not advance the list.");
            entry = unchecked(entry + stride);
        }
    }
}
